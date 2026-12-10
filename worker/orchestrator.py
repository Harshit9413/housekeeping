"""P2-T10 (simple POC, D-025): the Orchestrator. One `event.route` job = one event, routed once.

It applies the room change for the event (with a history row), then runs that event's agents in order
and logs each run. The job runs in one step: if any agent fails, the whole step is undone (db.jobs.run_one).
No AI here: routing is a fixed table (safety rule 1).
"""

from datetime import datetime, timezone

from sqlalchemy import text

from db.agent_runs import log_run
from db.rooms import change_room
from worker.agents import a01_assignment, a02_priority
from worker.agents.a04_readiness import agent as a04_readiness

BLOCKED = ("out_of_order", "out_of_service")

# event name -> (room change, agents in order as (name, fn)). fn(c, hotel_id, event) -> (status, output).
# Agents are added in P2-T11..T13. Event names: docs/EVENTS.md.
# Agent #4 (Room Readiness) must be the LAST agent in a route: app.agent stays set until the job step ends.
ROUTES = {
    "pms.checkout": ({"occupancy": "vacant", "condition": "dirty"}, (("agent:#2", a02_priority.run), ("agent:#1", a01_assignment.run))),
    "cleaning_done": ({"condition": "clean"}, (("agent:#4", a04_readiness.run),)),
    "inspection_passed": ({"condition": "inspected"}, (("agent:#4", a04_readiness.run),)),
    "inspection_failed": ({"condition": "dirty"}, (("agent:#1", a01_assignment.run),)),
    "repair_requested": ({}, (("agent:#4", a04_readiness.run),)),  # F-2: a repair takes Ready away (owner, 2026-12-10)
}


def route(c, hotel_id, payload):
    ev = c.execute(text("SELECT id, event_name, payload FROM events_outbox WHERE id = :e AND hotel_id = :h"),
                   {"e": payload["event_id"], "h": hotel_id}).one()  # fmt: skip
    if ev.event_name not in ROUTES:
        return  # not ours (yet): nothing to do
    changes, agents = ROUTES[ev.event_name]
    room_id = ev.payload["room_id"]
    cond = c.execute(text("SELECT condition FROM rooms WHERE id = :r AND hotel_id = :h FOR UPDATE"), {"r": room_id, "h": hotel_id}).scalar_one()
    # Never hide a blocked room (D-025): keep the block, still apply occupancy.
    # Only a clean room becomes Inspected: a Pass during rework keeps it dirty (ISS-037 MAJOR-1).
    if cond in BLOCKED or (ev.event_name == "inspection_passed" and cond != "clean"):
        changes = {k: v for k, v in changes.items() if k != "condition"}
    if changes:
        change_room(c, hotel_id, room_id, "orchestrator", "orchestrator", f"{ev.event_name} event", ev.id, **changes)
    for name, fn in agents:
        started = datetime.now(timezone.utc)
        status, output = fn(c, hotel_id, ev)
        log_run(c, hotel_id, name, ev.id, status, output, None, started)
