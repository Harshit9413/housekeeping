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
    # The guest left, so their Do Not Disturb / refused-service sign and green option go too.
    "pms.checkout": ({"occupancy": "vacant", "condition": "dirty", "dnd": False, "refused_service": False, "green_on": None}, (("agent:#2", a02_priority.run), ("agent:#1", a01_assignment.run))),
    # The guest is in the room (api/website.py, "Check in"). The time they were expected is over.
    "pms.checkin": ({"occupancy": "occupied", "arrival_at": None}, ()),
    "cleaning_done": ({"condition": "clean"}, (("agent:#4", a04_readiness.run),)),
    "inspection_passed": ({"condition": "inspected"}, (("agent:#4", a04_readiness.run),)),
    "inspection_failed": ({"condition": "dirty"}, (("agent:#1", a01_assignment.run),)),
    "repair_requested": ({}, (("agent:#4", a04_readiness.run),)),  # F-2: a repair takes Ready away (owner, 2026-12-10)
    # Step 2, POST /rooms/{id}/repair-done: the room needs cleaning after the repair; #2 and #1 make and give out the task.
    "repair_done": ({"condition": "dirty"}, (("agent:#2", a02_priority.run), ("agent:#1", a01_assignment.run))),
    # P3-T22: no room change; #2 puts the task first, #1 gives it out if no cleaner has it yet.
    "rush_requested": ({}, (("agent:#2", a02_priority.rush), ("agent:#1", a01_assignment.run))),
    # "Remove rush": only the place in the list changes, so #1 has nothing to do.
    "rush_removed": ({}, (("agent:#2", a02_priority.unrush),)),
    # Admin turned a cleaner off: #1 gives their unfinished task to another cleaner. No room change.
    "cleaner_turned_off": ({}, (("agent:#1", a01_assignment.run),)),
    # Admin turned a room off (#1 takes its open task back) or on again (#1 gives it out). The API saves the switch itself.
    "room_turned_off": ({}, (("agent:#1", a01_assignment.run),)),
    "room_turned_on": ({}, (("agent:#1", a01_assignment.run),)),
    # Step 3, POST /rooms/{id}/change (supervisor or manager). A block re-checks a Ready room (R5); Dirty gets a new task.
    "room_out_of_order": ({"condition": "out_of_order"}, (("agent:#4", a04_readiness.run),)),
    "room_out_of_service": ({"condition": "out_of_service"}, (("agent:#4", a04_readiness.run),)),
    "room_back_in_service": ({"condition": "dirty"}, (("agent:#2", a02_priority.run), ("agent:#1", a01_assignment.run))),
    "room_needs_cleaning": ({"condition": "dirty"}, (("agent:#2", a02_priority.run), ("agent:#1", a01_assignment.run))),
    # Step 2, POST /rooms/{id}/flags: the flag comes from the event; #1 takes the task back (on) or gives it out (off).
    "room_flag_changed": (lambda p: {p["flag"]: p["on"]}, (("agent:#1", a01_assignment.run),)),
    # Step 2, POST /rooms/{id}/arrival: only the time is saved; the order is worked out when read, so no agent runs.
    "arrival_time_set": (lambda p: {"arrival_at": p["at"]}, ()),
    # POST /guest/green (QR page): the guest skips cleaning today; #1 takes the task back (on) or gives it out (off).
    "green_option_set": (lambda p: {"green_on": p["day"] if p["on"] else None}, (("agent:#1", a01_assignment.run),)),
}
BLOCKS = ("room_out_of_order", "room_out_of_service")


def route(c, hotel_id, payload):
    ev = c.execute(text("SELECT id, event_name, payload FROM events_outbox WHERE id = :e AND hotel_id = :h"),
                   {"e": payload["event_id"], "h": hotel_id}).one()  # fmt: skip
    if ev.event_name not in ROUTES:
        return  # not ours (yet): nothing to do
    changes, agents = ROUTES[ev.event_name]
    if callable(changes):
        changes = changes(ev.payload)
    room_id = ev.payload["room_id"]
    cond = c.execute(text("SELECT condition FROM rooms WHERE id = :r AND hotel_id = :h FOR UPDATE"), {"r": room_id, "h": hotel_id}).scalar_one_or_none()
    if cond is None and c.execute(text("SELECT 1 FROM audit_log WHERE hotel_id = :h AND action = 'room_deleted' AND row_id = :r LIMIT 1"),
                                  {"h": hotel_id, "r": room_id}).first():  # fmt: skip
        return  # the admin deleted this new room before its first event was handled
    if cond is None:
        raise LookupError("event for a room that is not in this hotel")
    # Never hide a blocked room (D-025): keep the block, still apply occupancy. Only staff blocks and "back in service"
    # change a block, and "back in service" only lifts one (a late double click changes nothing).
    # Only a clean room becomes Inspected: a Pass during rework keeps it dirty (ISS-037 MAJOR-1).
    lifts = ev.event_name == "room_back_in_service"
    if (cond in BLOCKED) != lifts and ev.event_name not in BLOCKS or (ev.event_name == "inspection_passed" and cond != "clean"):
        changes = {k: v for k, v in changes.items() if k != "condition"}
    if changes:
        change_room(c, hotel_id, room_id, "orchestrator", "orchestrator", f"{ev.event_name} event", ev.id, **changes)
    if ev.event_name == "pms.checkout":  # the guest left: the next guest must not get their towels (api/guest.py)
        c.execute(text("UPDATE guest_requests SET status = 'cancelled', updated_at = now(), updated_by = 'orchestrator' "
                       "WHERE hotel_id = :h AND room_id = :r AND status = 'open'"), {"h": hotel_id, "r": room_id})  # fmt: skip
        # A repair stays open for the staff, but it is not the next guest's: they do not see it and can report their own.
        c.execute(text("UPDATE repairs SET guest_now = false WHERE hotel_id = :h AND room_id = :r AND guest_now"), {"h": hotel_id, "r": room_id})
    for name, fn in agents:
        started = datetime.now(timezone.utc)
        status, output = fn(c, hotel_id, ev)
        log_run(c, hotel_id, name, ev.id, status, output, None, started)
