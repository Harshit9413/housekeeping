"""P2-T10: the Orchestrator routes each event once, writes the room change and history, and logs each agent run.

Also the two database guards from migration 0009: every room change needs a history row (ISS-028),
and only agent #4 may set a task to Ready (safety rule 3).
Fake data only. owner() adds hotels and rooms; app code runs as hk_app inside hotel_tx(), so the hotel wall is in force.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from db import hotel_tx
from db.events import add_event
from db.jobs import run_one
from db.rooms import change_room
from tests.conftest import owner
from worker import orchestrator
from worker.orchestrator import route


@pytest.fixture(autouse=True)
def empty_queue():
    """Jobs left by other tests are run with no handlers, so they end as failed."""
    while run_one({}):
        pass


def new_room(occupancy="occupied", condition="clean"):
    """A fresh fake hotel with room 101 already in the given state (INSERT, so no history row)."""
    with owner().begin() as c:
        h = c.execute(text("INSERT INTO hotels (name, time_zone, created_by, updated_by) "
                           "VALUES ('Fake Route Hotel', 'Asia/Kolkata', 'test', 'test') RETURNING id")).scalar_one()
        r = c.execute(text("INSERT INTO rooms (hotel_id, number, floor, occupancy, condition, created_by, updated_by) "
                           "VALUES (:h, '101', 1, :o, :c, 'test', 'test') RETURNING id"),
                      {"h": h, "o": occupancy, "c": condition}).scalar_one()
    return h, r  # fmt: skip


def send(h, r, name, key="k1"):
    with hotel_tx(h) as c:
        add_event(c, h, name, key, {"room_id": str(r)}, by="test")
    while run_one({"event.route": route}):
        pass


def state(h, r):
    with hotel_tx(h) as c:
        room = c.execute(text("SELECT occupancy, condition FROM rooms WHERE id = :r"), {"r": r}).one()
        hist = c.execute(text("SELECT changed_by_type, event_id FROM room_status_history WHERE room_id = :r"),
                         {"r": r}).all()
        ev = c.execute(text("SELECT id FROM events_outbox")).scalars().all()
        jobs = c.execute(text("SELECT status FROM jobs")).scalars().all()
    return tuple(room), hist, ev, jobs  # fmt: skip


@pytest.mark.parametrize("name, before, after", [
    ("pms.checkout", ("occupied", "clean"), ("vacant", "dirty")),
    ("cleaning_done", ("vacant", "dirty"), ("vacant", "clean")),
    ("inspection_passed", ("vacant", "clean"), ("vacant", "inspected")),
    ("inspection_failed", ("vacant", "clean"), ("vacant", "dirty")),
])  # fmt: skip
def test_each_event_changes_room_with_history(name, before, after):
    h, r = new_room(*before)
    send(h, r, name)
    room, hist, ev, jobs = state(h, r)
    assert room == after
    assert hist == [("orchestrator", ev[0])]
    assert jobs == ["done"]


@pytest.mark.parametrize("block", ["out_of_order", "out_of_service"])
@pytest.mark.parametrize("name, occ_after", [
    ("pms.checkout", "vacant"), ("cleaning_done", "occupied"),
    ("inspection_passed", "occupied"), ("inspection_failed", "occupied"),
])  # fmt: skip
def test_no_event_hides_a_blocked_room(name, occ_after, block):
    """D-025: no event clears a block; a checkout still makes the room vacant."""
    h, r = new_room("occupied", block)
    send(h, r, name)
    room, _, _, jobs = state(h, r)
    assert (room, jobs) == ((occ_after, block), ["done"])


def test_event_for_another_hotels_room_changes_nothing():
    """Hotel wall: an event in hotel A naming hotel B's room fails; room B is untouched."""
    a, _ = new_room()
    b, rb = new_room()
    send(a, rb, "pms.checkout")
    assert state(b, rb)[:2] == (("occupied", "clean"), [])
    with hotel_tx(a) as c:  # hotel A cannot see room B, so read its jobs directly
        assert c.execute(text("SELECT status FROM jobs")).scalars().all() == ["failed"]


def test_bad_job_does_not_block_the_queue(monkeypatch):
    """A job that changes a room without history ends as failed (not stuck pending), and the next job still runs."""
    def sneaky(c, h, ev):
        c.execute(text("UPDATE rooms SET dnd = true WHERE id = :r"), {"r": ev.payload["room_id"]})
        return "ok", {}

    monkeypatch.setitem(orchestrator.ROUTES, "cleaning_done", ({}, (("agent:#99", sneaky),)))
    h, r = new_room("vacant", "dirty")
    send(h, r, "cleaning_done", key="bad")
    send(h, r, "inspection_failed", key="next")
    room, hist, _, jobs = state(h, r)
    assert sorted(jobs) == ["done", "failed"]
    assert len(hist) == 1  # only the good job's change


def test_unknown_event_changes_nothing():
    h, r = new_room()
    send(h, r, "lost_item.logged")
    room, hist, _, jobs = state(h, r)
    assert (room, hist, jobs) == (("occupied", "clean"), [], ["done"])


def test_same_event_twice_is_routed_once(monkeypatch):
    calls = []
    monkeypatch.setitem(orchestrator.ROUTES, "cleaning_done",
                        ({"condition": "clean"}, (("agent:#99", lambda c, h, ev: calls.append(ev.id) or ("ok", {})),)))
    h, r = new_room("vacant", "dirty")
    send(h, r, "cleaning_done", key="same")
    send(h, r, "cleaning_done", key="same")
    _, hist, ev, jobs = state(h, r)
    assert (len(ev), len(jobs), len(hist), calls) == (1, 1, 1, ev)  # fmt: skip


def test_agent_run_is_logged():
    h, r = new_room("vacant", "dirty")
    with pytest.MonkeyPatch.context() as m:
        m.setitem(orchestrator.ROUTES, "cleaning_done",
                  ({"condition": "clean"}, (("agent:#99", lambda c, h, ev: ("ok", {"room_id": str(r)})),)))
        send(h, r, "cleaning_done")
    with hotel_tx(h) as c:
        runs = c.execute(text("SELECT agent_name, status, input_event_id FROM agent_runs")).all()
        ev = c.execute(text("SELECT id FROM events_outbox")).scalar_one()
    assert runs == [("agent:#99", "ok", ev)]


def test_failing_agent_undoes_the_whole_step(monkeypatch):
    def boom(c, h, ev):
        raise RuntimeError("fake agent error")

    monkeypatch.setitem(orchestrator.ROUTES, "cleaning_done", ({"condition": "clean"}, (("agent:#99", boom),)))
    h, r = new_room("vacant", "dirty")
    send(h, r, "cleaning_done")
    room, hist, _, jobs = state(h, r)
    assert (room, hist, jobs) == (("vacant", "dirty"), [], ["failed"])


def test_room_change_without_history_is_refused():
    """ISS-028: a plain UPDATE skips history, so the database refuses it when the step ends."""
    h, r = new_room("vacant", "dirty")
    with pytest.raises(DBAPIError, match="room_status_history"), hotel_tx(h) as c:
        c.execute(text("UPDATE rooms SET condition = 'clean' WHERE id = :r"), {"r": r})
    assert state(h, r)[0] == ("vacant", "dirty")
    with hotel_tx(h) as c:  # not a state change, so no history needed
        c.execute(text("UPDATE rooms SET floor = 2 WHERE id = :r"), {"r": r})


def test_only_agent_4_can_set_ready():
    """Safety rule 3: a task may become ready only when app.agent is agent:#4 (set by agent #4 in P2-T13)."""
    h, r = new_room("vacant", "inspected")
    with owner().begin() as c:
        t = c.execute(text("INSERT INTO tasks (hotel_id, room_id, created_by, updated_by) "
                           "VALUES (:h, :r, 'test', 'test') RETURNING id"), {"h": h, "r": r}).scalar_one()
    ready = text("UPDATE tasks SET status = 'ready' WHERE id = :t")
    for who in (None, "agent:#3"):
        with pytest.raises(DBAPIError, match="only agent #4"), hotel_tx(h) as c:
            if who:
                c.execute(text("SELECT set_config('app.agent', :a, true)"), {"a": who})
            c.execute(ready, {"t": t})
    with hotel_tx(h) as c:
        c.execute(text("SELECT set_config('app.agent', 'agent:#4', true)"))
        c.execute(ready, {"t": t})
    with hotel_tx(h) as c:
        assert c.execute(text("SELECT status FROM tasks WHERE id = :t"), {"t": t}).scalar_one() == "ready"
    with hotel_tx(h) as c:  # other agents may still edit a task that is already ready
        c.execute(text("UPDATE tasks SET priority = 1 WHERE id = :t"), {"t": t})


def test_app_cannot_move_a_task_to_another_room():
    """ISS-037 M-1: the app login may change only the task columns the agents use, never room_id."""
    h, r = new_room("vacant", "dirty")
    with hotel_tx(h) as c:
        t = c.execute(text("INSERT INTO tasks (hotel_id, room_id, created_by, updated_by) "
                           "VALUES (:h, :r, 'test', 'test') RETURNING id"), {"h": h, "r": r}).scalar_one()
    for col in ("room_id", "hotel_id", "created_at", "created_by"):
        with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(h) as c:
            c.execute(text(f"UPDATE tasks SET {col} = {col} WHERE id = :t"), {"t": t})
    with owner().connect() as c:  # exactly these 7, so a later migration that gives back full UPDATE fails here
        cols = set(c.execute(text("SELECT column_name FROM information_schema.column_privileges WHERE "
                                  "table_name = 'tasks' AND grantee = 'hk_app' AND privilege_type = 'UPDATE'")).scalars())
    assert cols == {"status", "priority", "priority_reason", "staff_id", "assign_reason", "updated_at", "updated_by"}


def test_plain_update_after_change_room_is_refused():
    """ISS-028 gap closed (P2-T10 fix): each room change must add 1 to version, as change_room does."""
    h, r = new_room("vacant", "dirty")
    with pytest.raises(DBAPIError, match="room_status_history"), hotel_tx(h) as c:
        change_room(c, h, r, "orchestrator", "test", "fake change", condition="clean")
        c.execute(text("UPDATE rooms SET dnd = true WHERE id = :r"), {"r": r})
    assert state(h, r)[:2] == (("vacant", "dirty"), [])
    with hotel_tx(h) as c:  # two proper changes in one step are fine
        change_room(c, h, r, "orchestrator", "test", "fake change", condition="clean")
        change_room(c, h, r, "orchestrator", "test", "fake change", dnd=True)
    assert len(state(h, r)[1]) == 2


def test_one_open_task_per_room():
    """ISS-032 (2): a room has at most one task that is not ready yet."""
    h, r = new_room("vacant", "dirty")
    task = text("INSERT INTO tasks (hotel_id, room_id, created_by, updated_by) VALUES (:h, :r, 'test', 'test') RETURNING id")
    with hotel_tx(h) as c:
        t = c.execute(task, {"h": h, "r": r}).scalar_one()
    with pytest.raises(DBAPIError, match="uq_tasks_one_open_per_room"), hotel_tx(h) as c:
        c.execute(task, {"h": h, "r": r})
    with hotel_tx(h) as c:  # a not-ready task (rework, D-025) is still open
        c.execute(text("UPDATE tasks SET status = 'not_ready' WHERE id = :t"), {"t": t})
    with pytest.raises(DBAPIError, match="uq_tasks_one_open_per_room"), hotel_tx(h) as c:
        c.execute(task, {"h": h, "r": r})
    with hotel_tx(h) as c:  # once the task is ready, the room may get a new one
        c.execute(text("SELECT set_config('app.agent', 'agent:#4', true)"))
        c.execute(text("UPDATE tasks SET status = 'ready' WHERE id = :t"), {"t": t})
    with hotel_tx(h) as c:
        c.execute(task, {"h": h, "r": r})
