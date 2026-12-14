"""P2-T12: agent #1 Room Assignment. After #2 makes the task, #1 gives it to a free cleaner with a reason.

Free = a cleaner with a shift today that is not absent and under their limit (1 task = 1 credit until PI-15).
Fake data only. owner() adds staff, shifts and extra rooms; the agents run as hk_app inside hotel_tx().
"""

import pytest
from sqlalchemy import text

from db import hotel_tx
from db.events import add_event
from db.jobs import run_one
from db.rooms import change_room
from tests.conftest import owner
from tests.test_orchestrator import empty_queue, new_room, send  # noqa: F401 (fixture)
from worker.orchestrator import route


def cleaner(h, name, limit=8, shift="planned", kind="cleaner"):
    """A fake staff member with a shift today (shift=None: no shift today)."""
    with owner().begin() as c:
        s = c.execute(text("INSERT INTO staff (hotel_id, display_name, staff_kind, max_credits_per_shift, created_by, updated_by) "
                           "VALUES (:h, :n, :k, :m, 'test', 'test') RETURNING id"),
                      {"h": h, "n": name, "k": kind, "m": limit}).scalar_one()
        if shift:
            c.execute(text("INSERT INTO shifts (hotel_id, staff_id, shift_date, starts_at, ends_at, status, created_by, updated_by) "
                           "VALUES (:h, :s, (SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h), "
                           "now(), now() + interval '8 hours', :st, 'test', 'test')"),
                      {"h": h, "s": s, "st": shift})
    return s  # fmt: skip


def room(h, number, floor=1, late=False):
    with owner().begin() as c:
        return c.execute(text("INSERT INTO rooms (hotel_id, number, floor, occupancy, condition, late_checkout, created_by, updated_by) "
                              "VALUES (:h, :n, :f, 'occupied', 'clean', :l, 'test', 'test') RETURNING id"),
                         {"h": h, "n": number, "f": floor, "l": late}).scalar_one()  # fmt: skip


def task(h, r):
    with hotel_tx(h) as c:
        return c.execute(text("SELECT status, staff_id, assign_reason FROM tasks WHERE room_id = :r"), {"r": r}).one()


def runs_of_1(h):
    with hotel_tx(h) as c:
        return c.execute(text("SELECT status, output FROM agent_runs WHERE agent_name = 'agent:#1' ORDER BY started_at")).all()


def test_checkout_assigns_fewest_tasks_cleaner_with_reason():
    h, r1 = new_room()
    busy, free = cleaner(h, "Fake A"), cleaner(h, "Fake B")
    r2 = room(h, "102")
    send(h, r2, "pms.checkout", key="c0")  # first task goes to one of them
    first = task(h, r2).staff_id
    send(h, r1, "pms.checkout")
    t = task(h, r1)
    assert t.status == "assigned"
    assert t.staff_id == ({busy, free} - {first}).pop()
    assert t.assign_reason == "fewest tasks today: 0 of 8"
    assert runs_of_1(h)[-1].status == "ok"


def test_assignment_never_exceeds_limit():
    h, r1 = new_room()
    s = cleaner(h, "Fake A", limit=1)
    r2 = room(h, "102")
    send(h, r1, "pms.checkout", key="c1")
    send(h, r2, "pms.checkout", key="c2")
    assert task(h, r1)[:2] == ("assigned", s)
    assert task(h, r2)[:2] == ("pending", None)
    assert runs_of_1(h)[-1].status == "needs_review"
    assert runs_of_1(h)[-1].output["reason"] == "no cleaner free"


def test_cleaner_with_no_limit_gets_no_work():
    h, r = new_room()
    cleaner(h, "Fake A", limit=None)
    send(h, r, "pms.checkout")
    assert task(h, r)[:2] == ("pending", None)
    assert runs_of_1(h)[-1].status == "needs_review"


def test_assignment_counts_tasks_left_from_yesterday():
    """Night checkouts still waiting at the morning shift count against the limit too."""
    h, r1 = new_room()
    r2 = room(h, "102")
    for i, r in enumerate((r1, r2)):
        send(h, r, "pms.checkout", key=f"c{i}")  # nobody on shift: both wait
    with owner().begin() as c:
        c.execute(text("UPDATE tasks SET created_at = created_at - interval '1 day' WHERE hotel_id = :h"), {"h": h})
    s = cleaner(h, "Fake A", limit=1)
    send(h, room(h, "103"), "pms.checkout", key="c9")
    with hotel_tx(h) as c:
        assert c.execute(text("SELECT count(*) FROM tasks WHERE staff_id = :s"), {"s": s}).scalar_one() == 1


def test_no_cross_hotel_assignment():
    h_a, _ = new_room()
    cleaner(h_a, "Fake A")
    h_b, r_b = new_room()  # hotel B has no cleaner
    send(h_b, r_b, "pms.checkout")
    assert task(h_b, r_b)[:2] == ("pending", None)


def test_assignment_skips_absent_staff():
    h, r = new_room()
    cleaner(h, "Fake Absent", shift="absent")
    cleaner(h, "Fake No Shift", shift=None)
    cleaner(h, "Fake Fixer", kind="maintenance")
    gone = cleaner(h, "Fake Inactive")
    with owner().begin() as c:
        c.execute(text("UPDATE staff SET is_active = false WHERE id = :s"), {"s": gone})
    send(h, r, "pms.checkout")
    assert task(h, r)[:2] == ("pending", None)
    present = cleaner(h, "Fake Present", shift="present")
    send(h, room(h, "102"), "pms.checkout", key="c2")  # the next run also serves the waiting task
    assert task(h, r)[:2] == ("assigned", present)


def test_waiting_tasks_served_best_priority_then_floor_then_number():
    h, _ = new_room()
    late = room(h, "102", floor=1, late=True)  # priority 3: loses to priority 2 on a higher floor
    second = room(h, "210", floor=2)  # priority 2, same floor as "209": lower number first
    best = room(h, "209", floor=2)  # priority 2
    high_floor = room(h, "301", floor=3)  # priority 2
    for i, r in enumerate((late, second, best, high_floor)):
        send(h, r, "pms.checkout", key=f"c{i}")  # nobody on shift yet: all wait
    s = cleaner(h, "Fake A", limit=1)
    send(h, room(h, "999", floor=9), "pms.checkout", key="c9")
    assert task(h, best)[:2] == ("assigned", s)
    assert {task(h, r).status for r in (late, second, high_floor)} == {"pending"}


def test_assignment_does_not_move_room_in_cleaning_without_ok():
    """A second checkout of a room already assigned keeps its cleaner, even if another cleaner is now freer."""
    h, r = new_room()
    first = cleaner(h, "Fake A")
    send(h, r, "pms.checkout", key="c1")
    cleaner(h, "Fake B")
    with owner().begin() as c:  # Fake A now has more tasks than Fake B
        c.execute(text("INSERT INTO tasks (hotel_id, room_id, status, staff_id, created_by, updated_by) "
                       "VALUES (:h, :r, 'assigned', :s, 'test', 'test')"), {"h": h, "r": room(h, "102"), "s": first})
    send(h, r, "pms.checkout", key="c2")
    assert task(h, r)[:2] == ("assigned", first)


def test_rework_goes_to_same_cleaner():
    h, r = new_room()
    s = cleaner(h, "Fake A")
    send(h, r, "pms.checkout", key="c1")
    cleaner(h, "Fake B")  # freer now, but rework stays with Fake A
    send(h, r, "cleaning_done", key="d1")
    send(h, r, "inspection_failed", key="f1")
    assert task(h, r) == ("assigned", s, "rework after failed inspection")


def test_rework_goes_to_next_cleaner_when_first_is_absent():
    h, r = new_room()
    s = cleaner(h, "Fake A")
    send(h, r, "pms.checkout", key="c1")
    with owner().begin() as c:
        c.execute(text("UPDATE shifts SET status = 'absent' WHERE staff_id = :s"), {"s": s})
    other = cleaner(h, "Fake B")
    send(h, r, "inspection_failed", key="f1")
    t = task(h, r)
    assert t[:2] == ("assigned", other)
    assert t.assign_reason == "rework, first cleaner off shift; fewest tasks today: 0 of 8"


def test_rework_waits_with_reason_when_nobody_is_free():
    h, r = new_room()
    s = cleaner(h, "Fake A")
    send(h, r, "pms.checkout", key="c1")
    with owner().begin() as c:
        c.execute(text("UPDATE shifts SET status = 'absent' WHERE staff_id = :s"), {"s": s})
    send(h, r, "inspection_failed", key="f1")
    assert task(h, r) == ("pending", None, "rework, first cleaner off shift; waiting for a free cleaner")
    assert runs_of_1(h)[-1].output["unassigned"]["from_staff_id"] == str(s)


def test_rework_of_unassigned_task_says_rework_only():
    h, r = new_room()
    send(h, r, "pms.checkout", key="c1")  # nobody on shift: waits with no cleaner
    cleaner(h, "Fake A")
    send(h, r, "inspection_failed", key="f1")
    assert task(h, r).assign_reason == "rework; fewest tasks today: 0 of 8"


@pytest.mark.parametrize("block", ["out_of_order", "out_of_service"])
def test_blocked_room_gets_no_cleaner(block):
    """Owner decision (a), 2026-12-10: no normal cleaning for Out of order / Out of service; maintenance or a supervisor handles them."""
    h, r = new_room(condition=block)
    cleaner(h, "Fake A")
    send(h, r, "pms.checkout")
    assert task(h, r)[:2] == ("pending", None)


def test_rework_in_blocked_room_gets_no_cleaner():
    h, r = new_room()
    cleaner(h, "Fake A")
    send(h, r, "pms.checkout")
    with owner().begin() as c:
        change_room(c, h, r, "user", "test", "fake: room out of order", condition="out_of_order")
    send(h, r, "inspection_failed", key="f1")
    assert tuple(task(h, r)) == ("pending", None, "room out of order or out of service: no cleaning")


def flag(h, r, name, on, key):
    """The event POST /rooms/{id}/flags writes."""
    with hotel_tx(h) as c:
        add_event(c, h, "room_flag_changed", key, {"room_id": str(r), "flag": name, "on": on}, by="test")
    while run_one({"event.route": route}):
        pass


@pytest.mark.parametrize("name", ["dnd", "refused_service"])
def test_never_schedules_dnd_or_refused(name):
    """Step 2: a Do Not Disturb or refused-service room gets no cleaner, even when rushed."""
    h, r = new_room()
    send(h, r, "pms.checkout")  # no cleaner yet: the task waits
    with owner().begin() as c:
        change_room(c, h, r, "user", "test", "fake: guest is back", occupancy="occupied", **{name: True})
    cleaner(h, "Fake A")
    send(h, r, "rush_requested", key="rush")
    assert task(h, r)[:2] == ("pending", None)


@pytest.mark.parametrize("name, why", [("dnd", "guest asked: do not disturb"), ("refused_service", "guest refused service")])
def test_flag_takes_the_task_back_and_clearing_it_gives_it_out(name, why):
    h, r = new_room()
    a = cleaner(h, "Fake A")
    send(h, r, "pms.checkout")
    assert task(h, r)[:2] == ("assigned", a)
    flag(h, r, name, True, "on")
    assert tuple(task(h, r)) == ("pending", None, why)
    with hotel_tx(h) as c:
        assert c.execute(text(f"SELECT {name} FROM rooms WHERE id = :r"), {"r": r}).scalar() is True
    flag(h, r, name, False, "off")
    assert task(h, r)[:2] == ("assigned", a)


def test_checkout_clears_dnd_and_refused():
    """The guest left, so their Do Not Disturb sign goes with them; the room gets cleaned."""
    h, r = new_room()
    with owner().begin() as c:
        change_room(c, h, r, "user", "test", "fake: guest hung the sign", dnd=True, refused_service=True)
    cleaner(h, "Fake A")
    send(h, r, "pms.checkout")
    with hotel_tx(h) as c:
        assert tuple(c.execute(text("SELECT dnd, refused_service FROM rooms WHERE id = :r"), {"r": r}).one()) == (False, False)
    assert task(h, r).status == "assigned"
