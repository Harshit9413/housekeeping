"""Agent #1 Room Assignment (P2-T12). Code only, no AI. Emits no events.

Gives each waiting (pending) task to a free cleaner, with a reason. Never moves a task already given out.
Free = a cleaner with a shift today (hotel's own date) that is not absent, and under their limit.
1 task = 1 credit until PI-15. A cleaner with no limit set gets no work.
Rework (inspection_failed, D-025): the same cleaner gets the task back if still on shift.
A cleaner turned off or moved to another job by the admin (cleaner_turned_off): their unfinished task goes to another cleaner.
Out of order / Out of service rooms (also by an open repair, db.rooms.OUT) get no normal cleaning (owner decision (a), 2026-12-10).
Do Not Disturb / refused service (Step 2) / green option today: the room's task goes back to waiting and gets no cleaner
while it is on.
Waiting tasks go out by priority, then the sooner guest arrival (Step 2), then floor and room number.
A Fail after Ready takes Ready away: the task goes back to rework (owner decision F-2, 2026-12-10).
ponytail: no home-floor preference and no task_assigned event (removed from scope in the approved plan).
"""

from sqlalchemy import text

from db.rooms import ARRIVAL
from db.rooms import OUT as BLOCKED
from db.rooms import STAY_DONE

TODAY = "(SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h)"
# The guest said no: wait until a cleaner or supervisor clears it. Green counts only on its own hotel day.
HELD = f"(r.dnd OR r.refused_service OR coalesce(r.green_on = {TODAY}, false))"
WHY_HELD = {"dnd": "guest asked: do not disturb", "refused_service": "guest refused service",
            "green": "guest chose the green option: no cleaning today"}
ON_SHIFT = (f"s.is_active AND EXISTS (SELECT 1 FROM shifts sh WHERE sh.hotel_id = :h AND sh.staff_id = s.id "
            f"AND sh.shift_date = {TODAY} AND sh.status <> 'absent')")  # fmt: skip
# Every cleaner on shift today with their count of rooms; the supervisor's own moves (api/tasks.py) use the same numbers.
# n = the cleaner's open tasks (even ones left from yesterday) + tasks they finished today. Cleaned with the guest in = finished.
LOAD = ("SELECT s.id, s.display_name AS name, s.max_credits_per_shift AS lim, "
        "(SELECT count(*) FROM tasks t WHERE t.hotel_id = :h AND t.staff_id = s.id "
        f"AND ((t.status <> 'ready' AND NOT EXISTS (SELECT 1 FROM rooms r WHERE r.hotel_id = t.hotel_id AND r.id = t.room_id AND {STAY_DONE})) OR (t.updated_at AT TIME ZONE (SELECT time_zone FROM hotels WHERE id = :h))::date = {TODAY})) AS n "
        f"FROM staff s WHERE s.hotel_id = :h AND s.staff_kind = 'cleaner' AND {ON_SHIFT}")  # fmt: skip
FREEST = text(f"SELECT id, n, lim FROM ({LOAD}) x WHERE n < lim ORDER BY n, id LIMIT 1")


def give(c, h, task_id, staff_id, why):
    c.execute(text("UPDATE tasks SET status = 'assigned', staff_id = :s, assign_reason = :why, "
                   "updated_at = now(), updated_by = 'agent:#1' WHERE hotel_id = :h AND id = :t"),
              h | {"t": task_id, "s": staff_id, "why": why})  # fmt: skip
    return {"task_id": str(task_id), "staff_id": str(staff_id), "reason": why}


def run(c, hotel_id, ev):
    h = {"h": hotel_id}
    # One #1 run per hotel at a time, so two workers can never push one cleaner over their limit.
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"agent:#1:{hotel_id}"})
    rework, note, extra = None, "", {}
    if ev.event_name == "inspection_failed":
        # The open task if there is one, else the newest Ready one (F-2). #2 makes a new task only when the old one is Ready.
        t = c.execute(text(f"SELECT t.id, t.staff_id, t.status, {BLOCKED} AS blocked FROM tasks t JOIN rooms r ON r.hotel_id = t.hotel_id "
                           "AND r.id = t.room_id WHERE t.hotel_id = :h AND t.room_id = :r "
                           "ORDER BY t.status = 'ready', t.id DESC LIMIT 1 FOR UPDATE OF t"),
                      h | {"r": ev.payload["room_id"]}).one_or_none()  # fmt: skip
        if t is None:
            return "needs_review", {"reason": "no open task"}
        same = not t.blocked and t.staff_id and c.execute(text(f"SELECT 1 FROM staff s WHERE s.hotel_id = :h AND s.id = :s AND {ON_SHIFT}"),
                                        h | {"s": t.staff_id}).first()  # fmt: skip
        if same:
            return "ok", {"assigned": [give(c, h, t.id, t.staff_id, "rework after failed inspection")], "from_status": t.status}
        rework, note = t.id, ("rework, first cleaner off shift; " if t.staff_id else "rework; ")
        extra = {"unassigned": {"task_id": str(t.id), "from_staff_id": t.staff_id and str(t.staff_id)}, "from_status": t.status}
        c.execute(text("UPDATE tasks SET status = 'pending', staff_id = NULL, assign_reason = :why, updated_at = now(), "
                       "updated_by = 'agent:#1' WHERE hotel_id = :h AND id = :t"),
                  h | {"t": t.id, "why": "room out of order or out of service: no cleaning" if t.blocked else note + "waiting for a free cleaner"})  # fmt: skip
    if ev.event_name == "cleaner_turned_off":  # the admin turned a cleaner off: their unfinished room waits for another
        t = c.execute(text("SELECT t.id, t.staff_id, t.status FROM tasks t WHERE t.hotel_id = :h AND t.id = :t "
                           f"AND t.status IN ('assigned', 'cleaning') AND NOT EXISTS (SELECT 1 FROM staff s WHERE s.hotel_id = :h "
                           f"AND s.id = t.staff_id AND s.staff_kind = 'cleaner' AND {ON_SHIFT}) FOR UPDATE OF t"), h | {"t": ev.payload["task_id"]}).one_or_none()  # fmt: skip
        if t is not None:
            rework, note = t.id, "first cleaner turned off; "
            extra = {"unassigned": {"task_id": str(t.id), "from_staff_id": str(t.staff_id)}, "from_status": t.status}
            c.execute(text("UPDATE tasks SET status = 'pending', staff_id = NULL, assign_reason = :why, updated_at = now(), "
                           "updated_by = 'agent:#1' WHERE hotel_id = :h AND id = :t"), h | {"t": t.id, "why": note + "waiting for a free cleaner"})  # fmt: skip
    if ev.event_name == "room_turned_off" or ev.event_name in ("room_flag_changed", "green_option_set") and ev.payload["on"]:  # take the task back from its cleaner
        t = c.execute(text("SELECT id, staff_id, status FROM tasks WHERE hotel_id = :h AND room_id = :r "
                           "AND status IN ('pending', 'assigned', 'cleaning') FOR UPDATE"), h | {"r": ev.payload["room_id"]}).one_or_none()  # fmt: skip
        # Green never stops a cleaning already started (the API refuses it too; this covers a Start in between).
        if t is not None and not (t.status == "cleaning" and ev.event_name == "green_option_set"):
            extra = {"unassigned": {"task_id": str(t.id), "from_staff_id": t.staff_id and str(t.staff_id)}, "from_status": t.status}
            c.execute(text("UPDATE tasks SET status = 'pending', staff_id = NULL, assign_reason = :why, updated_at = now(), "
                           "updated_by = 'agent:#1' WHERE hotel_id = :h AND id = :t"), h | {"t": t.id, "why": "room turned off by the admin" if ev.event_name == "room_turned_off" else WHY_HELD[ev.payload.get("flag", "green")]})  # fmt: skip
    waiting = c.execute(text("SELECT t.id FROM tasks t JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id "
                             f"WHERE t.hotel_id = :h AND t.status = 'pending' AND NOT {BLOCKED} AND NOT {HELD} "
                             f"ORDER BY t.priority NULLS LAST, {ARRIVAL} NULLS LAST, r.floor, length(r.number), r.number FOR UPDATE OF t"),
                        h).scalars().all()  # fmt: skip
    done = []
    for task_id in waiting:
        s = c.execute(FREEST, h).one_or_none()
        if s is None:
            return "needs_review", {"reason": "no cleaner free", "assigned": done, "waiting": len(waiting) - len(done)} | extra
        done.append(give(c, h, task_id, s.id, (note if task_id == rework else "") + f"fewest tasks today: {s.n} of {s.lim}"))
    return "ok", {"assigned": done} | extra
