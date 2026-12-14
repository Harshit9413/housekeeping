"""P2-T11: agent #2 Cleaning Priority. On checkout it makes one pending task with a priority and a reason.

Fake data only. DND/refused and missing-data handling come in Phase 3 (approved plan).
"""

import pytest
from sqlalchemy import text

from db import hotel_tx
from db.rooms import change_room
from tests.test_orchestrator import empty_queue, new_room, send  # noqa: F401 (fixture)
from worker.agents.a02_priority import priority


@pytest.mark.parametrize("flags, expected", [
    ({}, (2, "departure")),
    ({"late_checkout": True}, (3, "late checkout")),
    ({"vip": True}, (1, "VIP")),
    ({"early_arrival": True}, (1, "early arrival")),
    ({"early_arrival": True, "vip": True, "late_checkout": True}, (1, "early arrival")),
    ({"vip": True, "late_checkout": True}, (1, "VIP")),
    ({"occupancy": "occupied"}, (2, "stay-over")),
])  # fmt: skip
def test_priority_order_and_reason(flags, expected):
    room = {"vip": False, "early_arrival": False, "late_checkout": False} | flags
    assert priority(**room) == expected


def tasks(h):
    with hotel_tx(h) as c:
        t = c.execute(text("SELECT id, status, priority, priority_reason FROM tasks")).all()
        runs = c.execute(text("SELECT agent_name, status, output FROM agent_runs WHERE agent_name = 'agent:#2' ORDER BY started_at")).all()
    return t, runs


def test_checkout_makes_one_pending_task():
    h, r = new_room("occupied", "clean")
    with hotel_tx(h) as c:
        change_room(c, h, r, "pms", "test", "fake VIP flag", vip=True)
    send(h, r, "pms.checkout")
    t, runs = tasks(h)
    assert [x[1:] for x in t] == [("pending", 1, "VIP")]
    assert runs == [("agent:#2", "ok", {"task_id": str(t[0].id), "priority": 1, "reason": "VIP"})]


def test_second_checkout_reuses_the_open_task():
    """ISS-032: a second checkout of the same room must not fail the job; the room keeps one open task
    and its priority is refreshed from the room's current flags. Each run keeps its own reason (rule 4)."""
    h, r = new_room("occupied", "clean")
    send(h, r, "pms.checkout", key="c1")
    with hotel_tx(h) as c:
        change_room(c, h, r, "pms", "test", "fake VIP flag", vip=True)
    send(h, r, "pms.checkout", key="c2")
    t, runs = tasks(h)
    assert [x[1:] for x in t] == [("pending", 1, "VIP")]
    assert [(x.status, x.output["priority"], x.output["reason"]) for x in runs] == [("ok", 2, "departure"), ("ok", 1, "VIP")]
    with hotel_tx(h) as c:
        assert c.execute(text("SELECT status FROM jobs")).scalars().all() == ["done", "done"]
