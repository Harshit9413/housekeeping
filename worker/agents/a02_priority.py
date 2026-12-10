"""Agent #2 Cleaning Priority (P2-T11). Code only, no AI. Emits no events.

On checkout it gives the room one open task with a priority (1 = first) and a reason.
ponytail: flags only; DND/refused, missing data, arrival times and rush come in Phase 3.
"""

from sqlalchemy import text


def priority(vip=False, early_arrival=False, late_checkout=False):
    """Pure rule, no database: (priority, reason)."""
    if early_arrival:
        return 1, "early arrival"
    if vip:
        return 1, "VIP"
    if late_checkout:
        return 3, "late checkout"
    return 2, "departure"


def run(c, hotel_id, ev):
    room_id = ev.payload["room_id"]
    flags = c.execute(text("SELECT vip, early_arrival, late_checkout FROM rooms WHERE id = :r AND hotel_id = :h"),
                      {"r": room_id, "h": hotel_id}).one()  # fmt: skip
    n, why = priority(**flags._mapping)
    # A second checkout reuses the room's open task (one open task per room, ISS-032) and refreshes its priority.
    task_id = c.execute(
        text("INSERT INTO tasks (hotel_id, room_id, priority, priority_reason, created_by, updated_by) "
             "VALUES (:h, :r, :p, :why, 'agent:#2', 'agent:#2') "
             "ON CONFLICT (hotel_id, room_id) WHERE status <> 'ready' DO UPDATE "
             "SET priority = EXCLUDED.priority, priority_reason = EXCLUDED.priority_reason, "
             # ISS-033: a task #4 found not ready waits for a cleaner again (#1 takes only pending).
             "status = CASE WHEN tasks.status = 'not_ready' THEN 'pending' ELSE tasks.status END, "
             "staff_id = CASE WHEN tasks.status = 'not_ready' THEN NULL ELSE tasks.staff_id END, "
             "updated_at = now(), updated_by = 'agent:#2' RETURNING id"),
        {"h": hotel_id, "r": room_id, "p": n, "why": why},
    ).scalar_one()
    return "ok", {"task_id": str(task_id), "priority": n, "reason": why}
