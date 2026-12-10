"""P2-T14: the one demo flow, end to end (D-025 point 8). Fake data only.

checkout → priority → assigned with a reason → Finish → Fail → same cleaner → Finish → Pass → Ready.
"""

from sqlalchemy import text

from db import hotel_tx
from tests.test_assignment import cleaner
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_readiness import OK, ev, hotel, last_4, room_ready


def look(h, r):
    with hotel_tx(h) as c:
        return c.execute(text("SELECT t.status, t.staff_id, t.priority, t.priority_reason, t.assign_reason, rm.condition "
                              "FROM tasks t JOIN rooms rm ON rm.id = t.room_id WHERE t.room_id = :r"), {"r": r}).one()  # fmt: skip


def test_checkout_to_ready_with_fail_and_rework():
    h, r = hotel()
    s = cleaner(h, "Fake A")

    ev(h, r, "pms.checkout", "c1")
    t = look(h, r)
    assert (t.status, t.staff_id, t.priority, t.priority_reason, t.condition) == ("assigned", s, 2, "departure", "dirty")
    assert t.assign_reason == "fewest tasks today: 0 of 8"  # a reason is always given
    cleaner(h, "Fake B")  # freer now, so "same cleaner" below really means rework kept Fake A

    ev(h, r, "cleaning_done", "d1", **OK)
    assert (look(h, r).status, last_4(h).output["failed"]) == ("not_ready", ["R3"])  # waits for the inspection

    ev(h, r, "inspection_failed", "f1")
    t = look(h, r)
    assert (t.status, t.staff_id, t.condition) == ("assigned", s, "dirty")  # back to the same cleaner
    assert t.assign_reason == "rework after failed inspection"

    ev(h, r, "inspection_passed", "p0")  # a Pass with no new cleaning does not count
    t = look(h, r)
    assert (t.status, t.condition) == ("not_ready", "dirty")  # ISS-037 MAJOR-1: a dirty room is never shown Inspected

    ev(h, r, "cleaning_done", "d2", **OK)
    ev(h, r, "inspection_passed", "p1")
    t = look(h, r)
    assert (t.status, t.staff_id, t.condition) == ("ready", s, "inspected")
    assert len(room_ready(h)) == 1
