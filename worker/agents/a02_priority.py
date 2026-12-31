"""Agent #2 Cleaning Priority (P2-T11). Code only, no AI. Emits no events.

On checkout it gives the room one open task with a priority (1 = first) and a reason.
Rush (P3-T22): the front desk's "Rush this room" puts the open task first; "Remove rush" gives it its normal priority again.
ponytail: flags only; missing data comes LATER. A sooner guest arrival sorts first inside the same priority (read time,
not a score: db.rooms.ARRIVAL). DND/refused rooms are held by agent #1 (Step 2).
"""

from sqlalchemy import text


def priority(vip=False, early_arrival=False, late_checkout=False, occupancy="vacant"):
    """Pure rule, no database: (priority, reason)."""
    if early_arrival:
        return 1, "early arrival"
    if vip:
        return 1, "VIP"
    if late_checkout:
        return 3, "late checkout"
    return 2, "stay-over" if occupancy == "occupied" else "departure"  # "Needs cleaning" with the guest still in


def run(c, hotel_id, ev):
    room_id = ev.payload["room_id"]
    flags = c.execute(text("SELECT vip, early_arrival, late_checkout, occupancy FROM rooms WHERE id = :r AND hotel_id = :h"),
                      {"r": room_id, "h": hotel_id}).one()  # fmt: skip
    n, why = priority(**flags._mapping)
    # A second checkout reuses the room's open task (one open task per room, ISS-032) and refreshes its priority.
    task_id = c.execute(
        text("INSERT INTO tasks (hotel_id, room_id, priority, priority_reason, created_by, updated_by) "
             "VALUES (:h, :r, :p, :why, 'agent:#2', 'agent:#2') "
             "ON CONFLICT (hotel_id, room_id) WHERE status <> 'ready' DO UPDATE "
             # A rush (priority 0) stays when #2 runs again, e.g. a second checkout before the room is cleaned.
             "SET priority = CASE WHEN tasks.priority = 0 THEN 0 ELSE EXCLUDED.priority END, "
             "priority_reason = CASE WHEN tasks.priority = 0 THEN tasks.priority_reason ELSE EXCLUDED.priority_reason END, "
             # ISS-033: a task #4 found not ready waits for a cleaner again (#1 takes only pending).
             "status = CASE WHEN tasks.status = 'not_ready' THEN 'pending' ELSE tasks.status END, "
             "staff_id = CASE WHEN tasks.status = 'not_ready' THEN NULL ELSE tasks.staff_id END, "
             "updated_at = now(), updated_by = 'agent:#2' RETURNING id"),
        {"h": hotel_id, "r": room_id, "p": n, "why": why},
    ).scalar_one()
    return "ok", {"task_id": str(task_id), "priority": n, "reason": why}


def undo(c, hotel_id, ev):
    """A checkout was taken back: the room's task is as before it. No task before = nothing to clean (not_ready, nobody's: the next
    checkout uses it again). A cleaner who started in the same moment keeps it."""
    was = c.execute(text("SELECT payload->'before'->'task' FROM events_outbox WHERE hotel_id = :h AND id = CAST(:e AS uuid)"),
                    {"h": hotel_id, "e": ev.payload["checkout_id"]}).scalar_one() or {}  # fmt: skip
    task_id = c.execute(text("UPDATE tasks SET status = coalesce(:s, 'not_ready'), staff_id = CAST(:st AS uuid), priority = coalesce(:p, priority), "
                             "priority_reason = coalesce(:pw, priority_reason), assign_reason = :aw, updated_at = now(), updated_by = 'agent:#2' "
                             "WHERE hotel_id = :h AND room_id = :r AND status IN ('pending', 'assigned') RETURNING id"),
                        {"h": hotel_id, "r": ev.payload["room_id"], "s": was.get("status"), "st": was.get("staff_id"), "p": was.get("priority"),
                         "pw": was.get("priority_reason"), "aw": was.get("assign_reason") if was else "checkout taken back"}).scalar()  # fmt: skip
    return "ok", {"task_id": task_id and str(task_id), "reason": "checkout taken back"}


RUSH = 0  # before every flag rule (1 = early arrival / VIP)


def rush(c, hotel_id, ev):
    """P3-T22 "Rush this room" (event rush_requested): the room's open task goes first in its cleaner's list."""
    why = f"rush: {ev.payload['reason'].replace('_', ' ')}"
    task_id = c.execute(
        text("UPDATE tasks SET priority = :p, priority_reason = :why, updated_at = now(), updated_by = 'agent:#2' "
             "WHERE hotel_id = :h AND room_id = :r AND status <> 'ready' RETURNING id"),
        {"p": RUSH, "why": why, "h": hotel_id, "r": ev.payload["room_id"]},
    ).scalar()  # fmt: skip
    if task_id is None:  # became Ready before the worker got here: nothing to rush
        return "ok", {"skipped": "no open task"}
    return "ok", {"task_id": str(task_id), "priority": RUSH, "reason": why}


def unrush(c, hotel_id, ev):
    """"Remove rush" (event rush_removed): the same rule as for a new task. Cleaner and status stay."""
    flags = c.execute(text("SELECT vip, early_arrival, late_checkout, occupancy FROM rooms WHERE id = :r AND hotel_id = :h"),
                      {"r": ev.payload["room_id"], "h": hotel_id}).one()  # fmt: skip
    n, why = priority(**flags._mapping)
    task_id = c.execute(text("UPDATE tasks SET priority = :p, priority_reason = :why, updated_at = now(), updated_by = 'agent:#2' "
                             "WHERE hotel_id = :h AND id = :t AND priority = :rush AND status <> 'ready' RETURNING id"),
                        {"p": n, "why": why, "h": hotel_id, "t": ev.payload["task_id"], "rush": RUSH}).scalar()  # fmt: skip
    if task_id is None:  # became Ready before the worker got here
        return "ok", {"skipped": "no rushed task"}
    return "ok", {"task_id": str(task_id), "priority": n, "reason": why}
