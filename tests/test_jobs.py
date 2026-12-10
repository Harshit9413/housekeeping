"""P2-T05: job queue in Postgres, no library (D-023). Simple POC.

Fake data only. owner() adds hotels; app code runs as hk_app, so the hotel wall is in force.
run_one() takes the oldest pending job of any hotel, so each test starts with an empty queue.
"""

import threading
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from db import hotel_tx, set_hotel
from db.jobs import add_job, run_one
from tests.conftest import owner


@pytest.fixture
def hotels():
    """Two fresh fake hotels: (a, b)."""
    with owner().begin() as c:
        return [
            c.execute(text("INSERT INTO hotels (name, time_zone, created_by, updated_by) "
                           "VALUES (:n, 'Asia/Kolkata', 'test', 'test') RETURNING id"), {"n": n}).scalar_one()
            for n in ("Fake Jobs Hotel A", "Fake Jobs Hotel B")
        ]  # fmt: skip


@pytest.fixture(autouse=True)
def empty_queue():
    """Jobs left by other tests are run with no handlers, so they end as failed."""
    while run_one({}):
        pass


def job(c, hotel_id, kind="room.check_ready"):
    add_job(c, hotel_id, kind, {"room_id": str(uuid.uuid4())}, by="test")


def statuses(c):
    return [r[0] for r in c.execute(text("SELECT status FROM jobs ORDER BY created_at"))]


def test_job_runs_once_and_is_marked_done(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a)
        assert statuses(c) == ["pending"]
    seen = []
    assert run_one({"room.check_ready": lambda c, h, p: seen.append((h, p))}) is True
    assert run_one({}) is False  # nothing left
    assert len(seen) == 1 and seen[0][0] == a and "room_id" in seen[0][1]
    with hotel_tx(a) as c:
        assert statuses(c) == ["done"]


def test_handler_error_marks_failed_and_undoes_its_changes(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a)

    def broken(c, h, p):
        c.execute(text("INSERT INTO rooms (hotel_id, number, floor, created_by, updated_by) "
                       "VALUES (:h, '101', 1, 'test', 'test')"), {"h": h})  # fmt: skip
        raise RuntimeError("fake failure")

    assert run_one({"room.check_ready": broken}) is True
    with hotel_tx(a) as c:
        assert statuses(c) == ["failed"]
        assert c.execute(text("SELECT count(*) FROM rooms")).scalar_one() == 0


def test_handler_that_hides_a_db_error_is_failed_and_does_not_block_the_queue(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a)

    def hides_error(c, h, p):
        try:
            c.execute(text("SELECT 1/0"))
        except DBAPIError:
            pass  # a buggy handler swallows the error; the step is still broken

    assert run_one({"room.check_ready": hides_error}) is True
    with hotel_tx(a) as c:
        assert statuses(c) == ["failed"]


def test_handler_that_switches_hotel_still_gets_its_job_marked(hotels):
    a, b = hotels
    with hotel_tx(a) as c:
        job(c, a)
    assert run_one({"room.check_ready": lambda c, h, p: set_hotel(c, b)}) is True
    assert run_one({}) is False  # not picked again
    with hotel_tx(a) as c:
        assert statuses(c) == ["done"]


def test_unknown_kind_is_failed(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a, "no.such.job")
    assert run_one({"room.check_ready": lambda c, h, p: None}) is True
    with hotel_tx(a) as c:
        assert statuses(c) == ["failed"]


def test_job_added_in_an_undone_step_never_runs(hotels):
    a, _ = hotels
    with pytest.raises(RuntimeError), hotel_tx(a) as c:
        job(c, a)
        raise RuntimeError("the change failed after the job was added")
    assert run_one({"room.check_ready": lambda c, h, p: None}) is False


def test_two_workers_never_take_the_same_job(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a)
    started, release, runs = threading.Event(), threading.Event(), []

    def slow(c, h, p):
        runs.append(h)
        started.set()
        release.wait(10)

    first = threading.Thread(target=run_one, args=({"room.check_ready": slow},))
    first.start()
    assert started.wait(10)
    assert run_one({"room.check_ready": slow}) is False  # the only job is taken: skipped, not waited for
    release.set()
    first.join(10)
    assert runs == [a]
    with hotel_tx(a) as c:
        assert statuses(c) == ["done"]


def test_handler_works_inside_the_jobs_hotel_wall(hotels):
    a, b = hotels
    with hotel_tx(b) as c:
        job(c, b)
    with hotel_tx(a) as c:
        job(c, a)
    seen = []

    def look(c, h, p):
        seen.append((h, c.execute(text("SELECT DISTINCT hotel_id FROM jobs")).scalars().all()))

    while run_one({"room.check_ready": look}):
        pass
    assert sorted(seen) == sorted([(a, [a]), (b, [b])])


def test_hotel_sees_only_its_own_jobs(hotels):
    a, b = hotels
    with hotel_tx(a) as c:
        job(c, a)
    with hotel_tx(b) as c:
        assert statuses(c) == []
        assert c.execute(text("UPDATE jobs SET status = 'done'")).rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        job(c, b)


def test_status_is_only_pending_done_or_failed(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a)
    with pytest.raises(DBAPIError, match="ck_jobs_status"), hotel_tx(a) as c:
        c.execute(text("UPDATE jobs SET status = 'lost'"))


@pytest.mark.parametrize("sql", [
    "DELETE FROM jobs",
    "UPDATE jobs SET payload = '{}'",
    "UPDATE jobs SET kind = 'other'",
    "INSERT INTO jobs (hotel_id, kind, status, created_by, updated_by) "
    "VALUES (current_setting('app.hotel_id')::uuid, 'x', 'done', 't', 't')",
])  # fmt: skip
def test_app_cannot_delete_or_rewrite_a_job(hotels, sql):
    a, _ = hotels
    with hotel_tx(a) as c:
        job(c, a)
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text(sql))
