"""P2-T13: agent #4 Room Readiness. The only code that sets a task to Ready (safety rule 3). Code only, no AI.

#4 runs after cleaning_done and inspection_passed. It counts only events after the room's newest checkout,
only the newest cleaning_done, and only an inspection newer than that cleaning_done (D-025).
Fake data only. owner() adds hotels, rooms and rule sets; the agents run as hk_app inside hotel_tx().
"""

from sqlalchemy import text

from db import hotel_tx
from db.events import add_event
from db.jobs import run_one
from tests.conftest import owner
from tests.test_assignment import cleaner, runs_of_1, task
from tests.test_orchestrator import empty_queue, new_room  # noqa: F401 (fixture)
from tests.test_readiness_rules import add_rules
from worker.orchestrator import route

OK = {"checklist_ok": True, "restock_ok": True}
ALL_BUT_R2 = {"R1": True, "R2": False, "R3": True, "R4": True, "R5": True, "R6": True}


def hotel(condition="clean", **rules):
    h, r = new_room(condition=condition)
    with owner().begin() as c:
        add_rules(c, h, 1, ALL_BUT_R2 | rules)
    return h, r


def ev(h, r, name, key, **extra):
    with hotel_tx(h) as c:
        add_event(c, h, name, key, {"room_id": str(r)} | extra, by="test")
    while run_one({"event.route": route}):
        pass


def last_4(h):
    with hotel_tx(h) as c:
        return c.execute(text("SELECT status, output FROM agent_runs WHERE agent_name = 'agent:#4' "
                              "ORDER BY started_at DESC LIMIT 1")).one()  # fmt: skip


def task_status(h, r):
    with hotel_tx(h) as c:
        return c.execute(text("SELECT status FROM tasks WHERE room_id = :r"), {"r": r}).scalar_one()


def room_ready(h):
    with hotel_tx(h) as c:
        return c.execute(text("SELECT payload FROM events_outbox WHERE event_name = 'room_ready'")).scalars().all()


def test_clean_then_inspected_is_ready_once():
    h, r = hotel()
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert task_status(h, r) == "not_ready"
    assert last_4(h).output["failed"] == ["R3"]  # waiting for the inspection
    ev(h, r, "inspection_passed", "p1")
    run = last_4(h)
    assert task_status(h, r) == "ready"
    assert (run.status, run.output["ready"], run.output["failed"], run.output["version"]) == ("ok", True, [], 1)
    [payload] = room_ready(h)
    assert payload == {"room_id": str(r), "task_id": run.output["task_id"], "rule_set_version": 1}


def test_ready_twice_same_event_once():
    h, r = hotel(R3=False)
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    ev(h, r, "cleaning_done", "d1", **OK)  # same key: saved once, routed once
    ev(h, r, "cleaning_done", "d2", **OK)  # a new one after Ready: no open task
    assert task_status(h, r) == "ready"
    assert len(room_ready(h)) == 1
    assert last_4(h) == ("needs_review", {"reason": "no open task"})


def test_each_rule_failing_alone_is_named():
    cases = {
        "R1": ({"restock_ok": True}, (), "clean", {}),
        "R6": ({"checklist_ok": True}, (), "clean", {}),
        "R3": (OK, (), "clean", {}),  # no inspection
        "R4": (OK, ("repair_requested",), "clean", {}),
        "R5": (OK, (), "out_of_order", {}),
        "R2": (OK, (), "clean", {"R2": True}),  # photos are not gathered in Phase 2: R2 on is never ready
    }
    for rule, (done, before, cond, rules) in cases.items():
        h, r = hotel(cond, **rules)
        ev(h, r, "pms.checkout", "c1")
        for i, name in enumerate(before):
            ev(h, r, name, f"b{i}")
        ev(h, r, "cleaning_done", "d1", **done)
        if rule != "R3":
            ev(h, r, "inspection_passed", "p1")
        assert last_4(h).output["failed"] == [rule], rule
        assert task_status(h, r) == "not_ready", rule
        assert room_ready(h) == [], rule


def test_repair_done_closes_the_repair():
    h, r = hotel(R3=False)
    ev(h, r, "repair_requested", "x1")
    ev(h, r, "repair_done", "x2")
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert task_status(h, r) == "ready"


def test_inspection_older_than_newest_cleaning_does_not_count():
    h, r = hotel()
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", checklist_ok=False, restock_ok=True)
    ev(h, r, "inspection_passed", "p1")
    assert last_4(h).output["failed"] == ["R1"]
    ev(h, r, "cleaning_done", "d2", **OK)
    assert last_4(h).output["failed"] == ["R3"]  # p1 was before d2
    assert task_status(h, r) == "not_ready"


def test_second_checkout_starts_over():
    """ISS-033: a not_ready task goes back to pending, and work from before the new checkout does not count."""
    h, r = hotel()
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert task_status(h, r) == "not_ready"
    ev(h, r, "pms.checkout", "c2")
    assert task_status(h, r) == "pending"  # so #1 can send a cleaner again
    ev(h, r, "inspection_passed", "p1")
    assert last_4(h).output["failed"] == ["R1", "R6"]  # d1 was before c2
    assert task_status(h, r) == "not_ready"


def test_two_hotels_two_rule_sets():
    a, ra = hotel(R3=False)
    b, rb = hotel()
    for h, r in ((a, ra), (b, rb)):
        ev(h, r, "pms.checkout", "c1")
        ev(h, r, "cleaning_done", "d1", **OK)
    assert (task_status(a, ra), task_status(b, rb)) == ("ready", "not_ready")


def test_newest_rule_set_version_is_used():
    h, r = hotel(R3=False)
    with owner().begin() as c:
        add_rules(c, h, 2, ALL_BUT_R2)  # v2 turns the inspection back on
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert (last_4(h).output["failed"], last_4(h).output["version"]) == (["R3"], 2)


def test_no_rule_set_is_never_ready_and_keeps_the_room_change():
    h, r = new_room()  # no rule set
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert last_4(h) == ("needs_review", {"reason": "no readiness rules"})
    assert task_status(h, r) == "pending"
    with hotel_tx(h) as c:
        assert c.execute(text("SELECT condition FROM rooms WHERE id = :r"), {"r": r}).scalar_one() == "clean"


def test_fail_then_pass_without_new_cleaning_is_not_ready():
    """D-025: after a Fail the cleaner must Finish again; the rejected cleaning does not count (QA B1)."""
    h, r = hotel()
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    ev(h, r, "inspection_failed", "f1")
    ev(h, r, "inspection_passed", "p1")
    assert last_4(h).output["failed"] == ["R1", "R6"]
    assert task_status(h, r) == "not_ready"
    ev(h, r, "cleaning_done", "d2", **OK)
    ev(h, r, "inspection_passed", "p2")
    assert task_status(h, r) == "ready"


def test_room_id_in_capitals_is_the_same_room():
    """QA F-1: a room id in another text form is saved in one form, so #4 still sees the new checkout."""
    h, r = hotel()
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    with hotel_tx(h) as c:
        add_event(c, h, "pms.checkout", "c2", {"room_id": str(r).upper()}, by="test")
    while run_one({"event.route": route}):
        pass
    ev(h, r, "inspection_passed", "p1")
    assert last_4(h).output["failed"] == ["R1", "R6"]  # d1 was before c2
    assert task_status(h, r) == "not_ready"


def test_second_checkout_clears_the_cleaner():
    """ISS-033: a not_ready task that gets a new checkout goes back to pending with no cleaner (QA verifier gap)."""
    h, r = hotel()
    s = cleaner(h, "Fake A")
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert task(h, r)[:2] == ("not_ready", s)
    with owner().begin() as c:  # nobody free, so #1 cannot give it back to anyone
        c.execute(text("UPDATE shifts SET status = 'absent' WHERE staff_id = :s"), {"s": s})
    ev(h, r, "pms.checkout", "c2")
    assert task(h, r)[:2] == ("pending", None)


def test_other_hotel_event_naming_my_room_does_not_count():
    """Hotel wall: hotel B's events that name hotel A's room never make A's room Ready (security L3)."""
    a, ra = hotel()
    b, _ = hotel()
    ev(a, ra, "pms.checkout", "c1")
    ev(b, ra, "cleaning_done", "d1", **OK)
    ev(b, ra, "inspection_passed", "p1")
    assert task_status(a, ra) == "pending"
    assert room_ready(a) == [] and room_ready(b) == []


def test_fail_after_ready_takes_ready_away():
    """F-2 (owner, 2026-12-10): a Fail after Ready sends the room back to rework; Ready again only after a new Finish and Pass."""
    h, r = hotel()
    s = cleaner(h, "Fake A")
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    ev(h, r, "inspection_passed", "p1")
    assert task_status(h, r) == "ready"
    ev(h, r, "inspection_failed", "f1")
    assert tuple(task(h, r)) == ("assigned", s, "rework after failed inspection")
    assert runs_of_1(h)[-1].output["from_status"] == "ready"  # rule 4: the log says Ready was taken away
    ev(h, r, "inspection_passed", "p2")
    assert task_status(h, r) == "not_ready"  # no new Finish yet
    ev(h, r, "cleaning_done", "d2", **OK)
    ev(h, r, "inspection_passed", "p3")
    assert task_status(h, r) == "ready"
    assert len(room_ready(h)) == 2  # the front desk is told again


def test_repair_after_ready_takes_ready_away():
    """F-2: a repair on a Ready room takes Ready away; after the repair is done, Ready again only at the next check."""
    h, r = hotel(R3=False)
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    assert task_status(h, r) == "ready"
    ev(h, r, "repair_requested", "x1")
    assert (task_status(h, r), last_4(h).output["failed"]) == ("not_ready", ["R4"])
    ev(h, r, "repair_done", "x2")
    assert task_status(h, r) == "pending"  # no automatic Ready: the room is dirty, so it is cleaned and checked again
    ev(h, r, "inspection_passed", "p1")
    assert task_status(h, r) == "not_ready"  # the cleaning before the repair does not count
    ev(h, r, "cleaning_done", "d2", **OK)
    assert task_status(h, r) == "ready"
    assert len(room_ready(h)) == 2


def test_repair_that_does_not_block_keeps_ready():
    """F-2 says "a blocking repair": blocks_room=false leaves Ready alone; one with blocks_room missing counts as blocking."""
    h, r = hotel(R3=False)
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "cleaning_done", "d1", **OK)
    ev(h, r, "repair_requested", "x1", blocks_room=False)
    assert (task_status(h, r), len(room_ready(h))) == ("ready", 1)  # still Ready, not told twice
    ev(h, r, "repair_requested", "x2", blocks_room=True)
    ev(h, r, "repair_requested", "x3", blocks_room=False)  # a small repair does not hide the big one
    assert task_status(h, r) == "not_ready"


def test_repair_before_ready_leaves_the_task_alone():
    h, r = hotel()
    s = cleaner(h, "Fake A")
    ev(h, r, "pms.checkout", "c1")
    ev(h, r, "repair_requested", "x1")
    assert task(h, r)[:2] == ("assigned", s)  # the cleaner keeps it; R4 is checked at Finish
