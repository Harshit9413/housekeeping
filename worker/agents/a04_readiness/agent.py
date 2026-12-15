"""Agent #4 Room Readiness (P2-T13). The ONLY code that sets a task to Ready (safety rule 3). Code only, no AI.

Facts come from events (D-025): only events after the room's newest checkout count, only the newest
cleaning_done, and only an inspection newer than that cleaning_done. R2 (photos) = the Finish had every photo
(photos_ok, set by the API); the AI photo check only advises and is not a fact here. Must run LAST in a route: app.agent stays set.
ponytail: R4 is one open/closed switch per room; per-issue repairs come with agent #6.
"""

from sqlalchemy import text
from sqlalchemy.exc import NoResultFound

from db.events import add_event
from worker.agents.a04_readiness.rules import active_rules, check_ready

NAMES = ("pms.checkout", "cleaning_done", "inspection_passed", "inspection_failed", "repair_requested", "repair_done")


def run(c, hotel_id, ev):
    h = {"h": hotel_id, "r": ev.payload["room_id"]}
    # The open task if there is one, else the newest Ready one. #2 makes a new task only when the old one is Ready.
    t = c.execute(text("SELECT id, status FROM tasks WHERE hotel_id = :h AND room_id = :r "
                       "ORDER BY status = 'ready', id DESC LIMIT 1 FOR UPDATE"), h).one_or_none()  # fmt: skip
    repair = ev.event_name in ("repair_requested", "room_out_of_order", "room_out_of_service")  # R4 or R5 can take Ready away
    if t is None or (t.status == "ready" and not repair):
        return "needs_review", {"reason": "no open task"}
    if repair and t.status != "ready":
        return "ok", {"task_id": str(t.id), "skipped": "not Ready yet: R4 and R5 are checked at the next Finish or Pass"}
    task = t.id  # a repair on a Ready room: checked again below, so R4 takes Ready away (owner decision F-2, 2026-12-10)
    try:
        rule_set = active_rules(c, hotel_id)
    except NoResultFound:
        return "needs_review", {"reason": "no readiness rules"}  # never ready; keep the room change

    done, inspection, repair_open = None, None, False
    for e in c.execute(text("SELECT event_name, payload FROM events_outbox WHERE hotel_id = :h AND payload->>'room_id' = :r "
                            "AND event_name = ANY(:n) ORDER BY created_at, id"), h | {"n": list(NAMES)}):  # fmt: skip
        if e.event_name in ("pms.checkout", "inspection_failed"):
            done, inspection = None, None  # dirty again: earlier work does not count (ISS-033); a Fail needs a new Finish (D-025)
        elif e.event_name == "cleaning_done":
            done, inspection = e.payload, None  # an older inspection does not count
        elif e.event_name.startswith("inspection_"):
            inspection = e.event_name
        elif e.event_name == "repair_done":
            done, inspection, repair_open = None, None, False  # the room is dirty again after a repair: clean and check again
        elif e.payload.get("blocks_room") is not False:  # R4 = a repair that blocks the room (F-2); missing counts as blocking
            repair_open = True
    cond = c.execute(text("SELECT condition FROM rooms WHERE hotel_id = :h AND id = :r"), h).scalar_one()
    facts = {
        "R1": (done or {}).get("checklist_ok"),
        "R2": (done or {}).get("photos_ok"),
        "R3": inspection == "inspection_passed",
        "R4": not repair_open,
        "R5": cond not in ("out_of_order", "out_of_service"),
        "R6": (done or {}).get("restock_ok"),
    }
    result = check_ready(rule_set, facts)
    if result["ready"] and t.status == "ready":
        return "ok", {"task_id": str(task)} | result  # still Ready (R4 off in this hotel): no change, no second message
    if result["ready"]:
        c.execute(text("SELECT set_config('app.agent', 'agent:#4', true)"))  # the Ready guard (migration 0009) checks this
    c.execute(text("UPDATE tasks SET status = :s, updated_at = now(), updated_by = 'agent:#4' WHERE hotel_id = :h AND id = :t"),
              {"s": "ready" if result["ready"] else "not_ready", "h": hotel_id, "t": task})  # fmt: skip
    if result["ready"]:
        add_event(c, hotel_id, "room_ready", f"room_ready:{task}:{ev.id}",
                  {"room_id": h["r"], "task_id": str(task), "rule_set_version": result["version"]}, by="agent:#4")  # fmt: skip
    return "ok", {"task_id": str(task)} | result
