"""P2-T07: agent_runs log table (simple POC). One row per finished agent run, add-only, with the hotel wall.

Fake data only. owner() adds hotels; app code runs as hk_app inside hotel_tx(), so the hotel wall is in force.
"""

from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from db import hotel_tx
from db.agent_runs import log_run
from db.events import add_event
from tests.conftest import owner


@pytest.fixture
def hotels():
    """Two fresh fake hotels, each with one event: ((a, event_a), (b, event_b))."""
    with owner().begin() as c:
        ids = [
            c.execute(text("INSERT INTO hotels (name, time_zone, created_by, updated_by) "
                           "VALUES (:n, 'Asia/Kolkata', 'test', 'test') RETURNING id"), {"n": n}).scalar_one()
            for n in ("Fake Runs Hotel A", "Fake Runs Hotel B")
        ]  # fmt: skip
    out = []
    for h in ids:
        with hotel_tx(h) as c:
            add_event(c, h, "pms.checkout", "checkout-101", {}, by="test")
            out.append((h, c.execute(text("SELECT id FROM events_outbox")).scalar_one()))
    return out


START = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)  # in the past, so finished_at (now) is later


def run(c, hotel_id, event_id, agent="agent:#4", status="ok"):
    return log_run(c, hotel_id, agent, event_id, status, {"room_ready": True}, None, START)


def runs(c):
    return c.execute(text("SELECT agent_name, status, output, error_reason FROM agent_runs ORDER BY agent_name")).all()


def test_run_is_saved(hotels):
    (a, ev), _ = hotels
    with hotel_tx(a) as c:
        assert run(c, a, ev) is True
    with hotel_tx(a) as c:
        assert runs(c) == [("agent:#4", "ok", {"room_ready": True}, None)]
        started, finished = c.execute(text("SELECT started_at, finished_at FROM agent_runs")).one()
        assert started == START and finished >= started


def test_finished_is_not_before_started_when_timed_inside_the_step(hotels):
    """The agent reads the clock inside its step; finished_at must still be later (now() is the step's start)."""
    (a, ev), _ = hotels
    with hotel_tx(a) as c:
        c.execute(text("SELECT 1"))  # the step has started
        started = datetime.now(timezone.utc)
        log_run(c, a, "agent:#4", ev, "ok", {}, None, started)
    with hotel_tx(a) as c:
        assert c.execute(text("SELECT finished_at >= started_at FROM agent_runs")).scalar_one() is True


def test_same_agent_same_event_twice_is_one_row(hotels):
    (a, ev), _ = hotels
    with hotel_tx(a) as c:
        assert run(c, a, ev) is True
        assert run(c, a, ev, status="error") is False
    with hotel_tx(a) as c:
        assert [r[1] for r in runs(c)] == ["ok"]


def test_two_agents_same_event_are_two_rows(hotels):
    (a, ev), _ = hotels
    with hotel_tx(a) as c:
        assert run(c, a, ev, agent="agent:#1") is True
        assert run(c, a, ev, agent="agent:#4") is True
    with hotel_tx(a) as c:
        assert [r[0] for r in runs(c)] == ["agent:#1", "agent:#4"]


def test_bad_status_is_refused(hotels):
    (a, ev), _ = hotels
    with pytest.raises(DBAPIError, match="ck_agent_runs_status"), hotel_tx(a) as c:
        run(c, a, ev, status="done")


def test_app_cannot_change_or_delete_a_run(hotels):
    (a, ev), _ = hotels
    with hotel_tx(a) as c:
        run(c, a, ev)
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text("UPDATE agent_runs SET status = 'error'"))
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text("DELETE FROM agent_runs"))


def test_hotel_wall(hotels):
    (a, ev_a), (b, ev_b) = hotels
    with hotel_tx(b) as c:
        run(c, b, ev_b)
    with hotel_tx(a) as c:
        assert runs(c) == []
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        run(c, b, ev_b, agent="agent:#1")
    # A run in hotel A cannot point at hotel B's event.
    with pytest.raises(DBAPIError, match="fk_agent_runs"), hotel_tx(a) as c:
        run(c, a, ev_b)
