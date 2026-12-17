"""P3-T20 (simple POC, D-025): the calls behind the cleaner, supervisor and manager screens. Code only, no AI.

Cleaner (phone): my rooms, one room with its checklist, Start, Finish.
Supervisor: rooms waiting for inspection, Pass, Fail. A person decides; the AI photo check (agent #3) only advises.
Manager: every room with counts by condition, and "Guest checked out" (stands in for the PMS, owner's rule).
Front desk (P3-T22): the same rooms without cleaner names, a ready time, and "Rush this room".
A person's action is saved as an event; the Orchestrator then changes the room and runs agents #1 #2 #4.
Only agent #4 ever sets Ready (safety rule 3). Another hotel's task or room is never seen (hotel walls): 404.
"""

import uuid
from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text

from api.auth import Me, fail, require
from db import hotel_tx
from db.events import add_event
from db.jobs import add_job
from db.models import MINIBAR_ITEMS
from db.photos import SLOTS, current_photos
from db.rooms import ARRIVAL

router = APIRouter(prefix="/api/v1")

# P3-T02: the fixed checklist, as (id, must-do). Words are in the screen's language file.
# Restocking is its own tick (readiness rule R6), not a must-do: an unticked restock keeps the room Not ready.
CHECKLIST = (("bed", True), ("bathroom", True), ("towels", True), ("floor", True), ("bin", True), ("dust", False))
MUST = {i for i, must in CHECKLIST if must}
FLAGS = ("vip", "early_arrival", "late_checkout", "dnd", "refused_service", "make_up_room")
GREEN = "coalesce(r.green_on = (SELECT (now() AT TIME ZONE hz.time_zone)::date FROM hotels hz WHERE hz.id = r.hotel_id), false) AS green"
ROOM = "r.number, r.floor, " + ", ".join(f"r.{f}" for f in FLAGS) + ", " + GREEN  # green: the guest skips cleaning today
JOIN = "JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
ORDER = f"ORDER BY t.priority NULLS LAST, {ARRIVAL} NULLS LAST, r.floor, length(r.number), r.number"  # sooner guest first
INSPECTORS = ("supervisor", "manager")
# ponytail: the type follows the room now: guest still in = stayover, else departure.
# pickup / deep clean come with a real cleaning_type column (DATA_MODEL, LATER).
TYPE = "CASE WHEN r.occupancy = 'occupied' THEN 'stayover' ELSE 'departure' END AS cleaning_type"


class PassIn(BaseModel):
    reason: str = Field(default="", max_length=200)  # needed when the AI photo check said FAIL


class FinishIn(BaseModel):
    done: list[str] = Field(default=[], max_length=len(CHECKLIST))  # ticked checklist ids
    restocked: bool = False
    minibar: dict[Literal[MINIBAR_ITEMS], int] = Field(default={})  # item -> how many the guest used (1-20 each)


def my_task(c, me: Me, task_id):
    """The cleaner's own task, locked. Someone else's task (or another hotel's) is 404, the same as a missing one."""
    row = c.execute(text(f"SELECT t.id, t.room_id, t.status, t.priority, t.priority_reason, {ROOM}, r.occupancy, {TYPE}, r.version "
                         f"FROM tasks t {JOIN} WHERE t.id = :t AND s.user_id = :u FOR UPDATE OF t"),
                    {"t": task_id, "u": me.user_id}).mappings().first()  # fmt: skip
    if row is None:
        raise fail(404, "NOT_FOUND", "Task not found.")
    return row


def set_status(c, task_id, status, me: Me):
    c.execute(text("UPDATE tasks SET status = :s, updated_at = now(), updated_by = :by WHERE id = :t"),
              {"s": status, "by": str(me.user_id), "t": task_id})  # fmt: skip


@router.get("/tasks/mine")
def my_rooms(me: Me = Depends(require("staff"))) -> list[dict]:
    """E-01: my rooms to clean, first one first (priority from agent #2, then floor and number)."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text(f"SELECT t.id, t.status, t.priority, t.priority_reason, {ROOM}, {TYPE} FROM tasks t {JOIN}"
                              f"WHERE s.user_id = :u AND t.status IN ('assigned', 'cleaning') {ORDER}"),
                         {"u": me.user_id}).mappings()  # fmt: skip
        return [dict(r) for r in rows]


@router.get("/tasks/mine/done")
def my_done_today(me: Me = Depends(require("staff"))) -> dict:
    """My rooms finished today (for "X of Y done"). A room sent back by a Fail is open again, so not counted."""
    with hotel_tx(me.hotel_id) as c:
        n = c.execute(text(f"SELECT count(*) FROM tasks t {JOIN}WHERE s.user_id = :u AND t.status NOT IN ('assigned', 'cleaning') "
                           "AND EXISTS (SELECT 1 FROM events_outbox e, hotels h WHERE h.id = t.hotel_id AND e.hotel_id = t.hotel_id AND e.event_name = 'cleaning_done' "
                           "AND e.payload->>'task_id' = t.id::text AND (e.created_at AT TIME ZONE h.time_zone)::date = "
                           "(now() AT TIME ZONE h.time_zone)::date)"),
                      {"u": me.user_id}).scalar()  # fmt: skip
        return {"done": n}


@router.get("/tasks/{task_id}")
def one_room(task_id: uuid.UUID, me: Me = Depends(require("staff"))) -> dict:
    """E-02: one of my rooms with the fixed checklist, the photos taken this round and whether Finish needs them."""
    with hotel_tx(me.hotel_id) as c:
        row = dict(my_task(c, me, task_id))
        photos = current_photos(c, me.hotel_id, row["id"])
        needed = c.execute(text(PHOTO_SETTINGS), {"h": me.hotel_id}).one().r2
    del row["version"]  # room_id stays: the phone needs it for POST /rooms/{id}/flags
    return row | {"checklist": [{"id": i, "must": m} for i, m in CHECKLIST], "photos": photos, "photos_needed": needed}


@router.post("/tasks/{task_id}/start", status_code=204)
def start(task_id: uuid.UUID, me: Me = Depends(require("staff"))) -> None:
    with hotel_tx(me.hotel_id) as c:
        t = my_task(c, me, task_id)
        if t["status"] != "assigned":
            raise fail(409, "WRONG_STEP", "This room cannot be started now.")
        set_status(c, t["id"], "cleaning", me)
        add_event(c, me.hotel_id, "cleaning_started", f"{t['id']}:started:{t['version']}",
                  {"room_id": t["room_id"], "task_id": str(t["id"])}, by=str(me.user_id))  # fmt: skip


@router.post("/tasks/{task_id}/finish", status_code=204)
def finish(task_id: uuid.UUID, body: FinishIn, me: Me = Depends(require("staff"))) -> None:
    done = set(body.done)
    if not done <= {i for i, _ in CHECKLIST}:
        raise fail(400, "BAD_INPUT", "Unknown checklist item.")
    if not all(1 <= q <= 20 for q in body.minibar.values()):
        raise fail(400, "BAD_INPUT", "Minibar count must be 1 to 20.")
    with hotel_tx(me.hotel_id) as c:
        t = my_task(c, me, task_id)
        if t["status"] != "cleaning":
            raise fail(409, "WRONG_STEP", "Press Start first.")
        if MUST - done:
            raise fail(409, "CHECKLIST_OPEN", "Tick every must-do item first.")
        h = c.execute(text(PHOTO_SETTINGS), {"h": me.hotel_id}).one()
        photos = current_photos(c, me.hotel_id, t["id"])
        if h.r2 and set(SLOTS) - set(photos):
            raise fail(409, "PHOTOS_MISSING", "Take every photo first.")
        set_status(c, t["id"], "inspecting", me)
        for item, qty in body.minibar.items():  # the front desk decides later: charged or not (api/minibar.py)
            c.execute(text("INSERT INTO minibar_uses (hotel_id, room_id, task_id, item, qty, cleaning_type, created_by, updated_by) "
                           "VALUES (:h, :r, :t, :i, :q, :ty, :by, :by) ON CONFLICT DO NOTHING"),  # rework Finish: first count stays
                      {"h": me.hotel_id, "r": t["room_id"], "t": t["id"], "i": item, "q": qty, "ty": t["cleaning_type"],
                       "by": str(me.user_id)})  # fmt: skip
        # The room version goes up on every room change, so each cleaning round (after a Fail) gets its own key.
        add_event(c, me.hotel_id, "cleaning_done", f"{t['id']}:done:{t['version']}",
                  {"room_id": t["room_id"], "task_id": str(t["id"]), "checklist_ids": sorted(done),
                   "checklist_ok": True, "restock_ok": body.restocked, "photos": photos,
                   "photos_ok": set(photos) == set(SLOTS),
                   "cleaning_type": t["cleaning_type"], "minibar_items": sum(body.minibar.values())}, by=str(me.user_id))  # fmt: skip
        if h.ai:  # advice for the supervisor, in the background; it never sets a status (agent #3)
            add_job(c, me.hotel_id, "photo.check", {"task_id": str(t["id"])}, by=str(me.user_id))


# R2 (photos) counts as on when the hotel has a rule set and R2 is not switched off (same as rules.check_ready).
# No rule set: no photos are asked for; agent #4 never makes such a room ready anyway.
PHOTO_SETTINGS = ("SELECT coalesce(h.inspection_mode = 'ai', false) AS ai, coalesce((SELECT coalesce(s.rules->>'R2', 'true') <> 'false' "
                  "FROM readiness_rule_sets s WHERE s.hotel_id = h.id ORDER BY s.version DESC LIMIT 1), false) AS r2 "
                  "FROM hotels h WHERE h.id = :h")


# ISS-046: only the room's newest task counts (an older task of the same room is never inspected again).
NEWEST = "NOT EXISTS (SELECT 1 FROM tasks n WHERE n.hotel_id = t.hotel_id AND n.room_id = t.room_id AND n.id > t.id)"
# The task's newest Finish: an inspection belongs to that cleaning (D-025).
LAST_DONE = ("SELECT e.id, (e.payload->>'restock_ok')::boolean AS restock_ok, e.payload->'photos' AS photos FROM events_outbox e "
             "WHERE e.hotel_id = t.hotel_id AND e.event_name = 'cleaning_done' AND e.payload->>'task_id' = t.id::text "
             "ORDER BY e.created_at DESC, e.id DESC LIMIT 1")
# Agent #3's advice on that Finish (one run per Finish), or NULL while it runs or when the hotel has no AI check.
AI = "(SELECT a.output FROM agent_runs a WHERE a.hotel_id = t.hotel_id AND a.agent_name = 'agent:#3' AND a.input_event_id = d.id)"


@router.get("/inspections")
def to_inspect(me: Me = Depends(require(*INSPECTORS))) -> list[dict]:
    """S-03: rooms waiting for Pass or Fail (Clean, task open), and rooms passed but still Not ready (Fail only, ISS-046)."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text(f"SELECT t.id, t.priority_reason, {ROOM}, s.display_name AS cleaner, "
                              f"r.condition = 'inspected' AS passed, d.photos, {AI} AS ai FROM tasks t {JOIN}CROSS JOIN LATERAL ({LAST_DONE}) d "
                              f"WHERE {NEWEST} AND ((r.condition = 'clean' AND t.status <> 'ready') "
                              f"OR (r.condition = 'inspected' AND t.status = 'not_ready')) {ORDER}")).mappings()  # fmt: skip
        return [dict(r) for r in rows]


def inspect(task_id, me: Me, passed: bool, reason: str = "") -> None:
    # Pass: a Clean room whose task is open. Fail: also a passed room, Ready or not (D-026 F-2: a Fail after Ready is rework).
    rule = "r.condition = 'clean' AND t.status <> 'ready'" if passed else "r.condition IN ('clean', 'inspected')"
    with hotel_tx(me.hotel_id) as c:
        # lock order r, t matches the worker (room first, then task), so the two cannot deadlock
        t = c.execute(text(f"SELECT t.id, t.room_id, r.condition, d.id AS done_id, d.restock_ok, {AI}->>'verdict' AS ai FROM tasks t "
                           f"JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id CROSS JOIN LATERAL ({LAST_DONE}) d "
                           f"WHERE t.id = :t AND {rule} AND {NEWEST} FOR UPDATE OF r, t"), {"t": task_id}).first()  # fmt: skip
        if t is None:  # no such task, an old task, no Finish yet, or not waiting
            raise fail(404, "NOT_FOUND", "No room waiting for inspection.")
        # ISS-044 (owner): no Pass while restocking is open, or agent #4 (R6) would leave the room stuck at Not ready.
        if passed and t.restock_ok is not True:
            raise fail(409, "RESTOCK_OPEN", "Restocking is not done. Fail the room so the cleaner can restock.")
        # The AI only advises: a person may Pass over an AI FAIL, but says why (kept in the event).
        if passed and t.ai == "FAIL" and not reason.strip():
            raise fail(409, "REASON_NEEDED", "The photo check found a problem. Say why the room passes.")
        # One Pass or Fail per cleaning; after a Pass, one more Fail (its own key) can still send the room back.
        name = "inspection_passed" if passed else "inspection_failed"
        key = "fail" if t.condition == "inspected" else "inspection"
        payload = {"room_id": t.room_id, "task_id": str(t.id)} | ({"reason": reason.strip()} if reason.strip() else {})
        if not add_event(c, me.hotel_id, name, f"{key}:{t.done_id}", payload, by=str(me.user_id)):
            raise fail(409, "ALREADY_INSPECTED", "This cleaning was already inspected.")


@router.post("/tasks/{task_id}/pass", status_code=204)
def pass_(task_id: uuid.UUID, body: PassIn | None = None, me: Me = Depends(require(*INSPECTORS))) -> None:
    inspect(task_id, me, True, body.reason if body else "")


@router.post("/tasks/{task_id}/fail", status_code=204)
def fail_(task_id: uuid.UUID, me: Me = Depends(require(*INSPECTORS))) -> None:
    inspect(task_id, me, False)


# ponytail: about 30 minutes per room in the cleaner's queue (the room itself counts); real times from history LATER (PI-15).
MINUTES_PER_ROOM = 30
QUEUE = (f"SELECT t.id, row_number() OVER (PARTITION BY t.staff_id {ORDER}) AS n FROM tasks t JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id "
         "WHERE t.status IN ('assigned', 'cleaning')")
# Late: the guest's arrival time comes before the room's ready time. No ready time yet (nobody has the room): late
# within this many minutes of the arrival. ponytail: a fixed margin, per-hotel setting if managers ask.
LATE_MARGIN_MINUTES = 60
RUSH_REASONS = ("guest_waiting", "early_arrival", "vip_arrival")  # a pick list, so no guest name is ever saved


@router.get("/rooms")
def rooms(me: Me = Depends(require("manager", "supervisor", "front_desk"))) -> dict:
    """M-01 and F-01: every room with its newest task (open, or Ready from #4), a code-only ready time, the next guest's
    arrival time and "late" (that guest would wait), and how many rooms are in each condition. The front desk never sees who cleans (PERMISSIONS: no staff data for front desk)."""
    with hotel_tx(me.hotel_id) as c:
        rows = [dict(r) for r in c.execute(text(
            f"SELECT r.id, {ROOM}, r.occupancy, r.condition, t.status AS task_status, s.display_name AS cleaner, "
            f"q.n * {MINUTES_PER_ROOM} AS ready_in_minutes, coalesce(t.priority = 0 AND t.status <> 'ready', false) AS rushed, "
            f"{ARRIVAL} AS arrival_at, coalesce(t.status IS DISTINCT FROM 'ready' AND NOT (t.id IS NULL AND r.condition = 'inspected') "
            f"AND now() + interval '1 minute' * "
            f"coalesce(q.n * {MINUTES_PER_ROOM}, {LATE_MARGIN_MINUTES}) > {ARRIVAL}, false) AS late "
            "FROM rooms r LEFT JOIN LATERAL (SELECT * FROM tasks t WHERE t.hotel_id = r.hotel_id AND t.room_id = r.id "
            "ORDER BY t.id DESC LIMIT 1) t ON true "  # task ids are uuidv7: newest last
            "LEFT JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
            f"LEFT JOIN ({QUEUE}) q ON q.id = t.id "
            "ORDER BY r.floor, length(r.number), r.number")).mappings()]  # fmt: skip
    if me.role == "front_desk":
        for r in rows:
            r["cleaner"] = None
    return {"rooms": rows, "counts": Counter(r["condition"] for r in rows)}


class RushIn(BaseModel):
    reason: Literal[RUSH_REASONS]


@router.post("/rooms/{room_id}/rush", status_code=204)
def rush(room_id: uuid.UUID, body: RushIn, me: Me = Depends(require("manager", "supervisor", "front_desk"))) -> None:
    """F-02 "Rush this room": event rush_requested; agent #2 puts the room's open task first. Once per task."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("SELECT r.id, t.id AS task_id FROM rooms r LEFT JOIN tasks t ON t.hotel_id = r.hotel_id "
                           "AND t.room_id = r.id AND t.status <> 'ready' WHERE r.id = :r"), {"r": room_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if r.task_id is None:
            raise fail(409, "NOTHING_TO_RUSH", "This room is not waiting for cleaning.")
        if not add_event(c, me.hotel_id, "rush_requested", f"rush:{r.task_id}",
                         {"room_id": r.id, "task_id": str(r.task_id), "reason": body.reason}, by=str(me.user_id)):  # fmt: skip
            raise fail(409, "ALREADY_RUSHED", "This room is already rushed.")


@router.post("/rooms/{room_id}/checkout", status_code=204)
def checkout(room_id: uuid.UUID, me: Me = Depends(require("manager"))) -> None:
    """"Guest checked out": the same event the PMS would send, so agents #2 and #1 make and give out the task."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("SELECT id, occupancy, version FROM rooms WHERE id = :r FOR UPDATE"), {"r": room_id}).first()
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if r.occupancy == "vacant":
            raise fail(409, "ALREADY_VACANT", "This room has no guest.")
        add_event(c, me.hotel_id, "pms.checkout", f"checkout:{r.id}:{r.version}", {"room_id": r.id}, by=str(me.user_id))


# Step 3: the supervisor or manager changes one room. Never Clean, Inspected or Ready (only cleaning, Pass and agent #4 do
# that) and never occupancy (PMS only). The Orchestrator applies the change with a history row.
ROOM_ACTIONS = ("needs_cleaning", "out_of_order", "out_of_service", "back_in_service")


class ChangeIn(BaseModel):
    action: Literal[ROOM_ACTIONS]


@router.post("/rooms/{room_id}/change", status_code=204)
def change(room_id: uuid.UUID, body: ChangeIn, me: Me = Depends(require(*INSPECTORS))) -> None:
    """Event room_<action>: Out of order / Out of service (agent #4 takes Ready away), Back in service or Needs cleaning
    (Dirty, then agents #2 and #1 make and give out a cleaning task)."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("SELECT r.id, r.condition, r.version, EXISTS (SELECT 1 FROM tasks t WHERE t.hotel_id = r.hotel_id "
                           "AND t.room_id = r.id AND t.status <> 'ready') AS open FROM rooms r WHERE r.id = :r FOR UPDATE OF r"),
                      {"r": room_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        blocked, a = r.condition in ("out_of_order", "out_of_service"), body.action
        if (a == "back_in_service" and not blocked) or a == r.condition or (
            a == "needs_cleaning" and (r.condition not in ("clean", "inspected") or r.open)):
            raise fail(409, "WRONG_STATE", "This room cannot change that way now.")
        if not add_event(c, me.hotel_id, f"room_{a}", f"{a}:{r.id}:{r.version}", {"room_id": r.id}, by=str(me.user_id)):
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")  # a double click before the worker ran


# A cleaner may act only on a room they hold now (assigned or cleaning); another room is "not found".
MINE = ("AND EXISTS (SELECT 1 FROM tasks t JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
        "WHERE t.hotel_id = r.hotel_id AND t.room_id = r.id AND t.status IN ('assigned', 'cleaning') AND s.user_id = :u)")


# Step 2: Do Not Disturb / refused service (and taking off the guest's green option: the QR code is the same for every stay,
# so a past guest could set it; the board shows 🌿 and staff can remove it). The cleaner marks their own room; a supervisor or manager can set or clear any room.
# Agent #1 takes the task back (pending, no cleaner) and gives it to nobody while a flag is on, even when rushed.
class FlagIn(BaseModel):
    flag: Literal["dnd", "refused_service", "green"]
    on: bool = Field(strict=True)


@router.post("/rooms/{room_id}/flags", status_code=204)
def set_flag(room_id: uuid.UUID, body: FlagIn, me: Me = Depends(require("manager", "supervisor", "staff"))) -> None:
    """Event room_flag_changed: the Orchestrator sets the flag (with a history row), then agent #1 runs."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text(f"SELECT r.id, r.occupancy, r.dnd, r.refused_service, {GREEN}, r.version FROM rooms r WHERE r.id = :r "
                           f"{MINE if me.role == 'staff' else ''} FOR UPDATE OF r"), {"r": room_id, "u": me.user_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if getattr(r, body.flag) == body.on or (body.on and (r.occupancy == "vacant" or body.flag == "green")):
            raise fail(409, "WRONG_STATE", "This room cannot change that way now.")
        if body.flag == "green":  # only the guest turns it on (QR page); staff only take it off
            if not add_event(c, me.hotel_id, "green_option_set", f"green:{r.id}:False:{r.version}",
                             {"room_id": r.id, "on": False}, by=str(me.user_id)):  # fmt: skip
                raise fail(409, "TRY_AGAIN", "This change is already on its way.")
            return
        if not add_event(c, me.hotel_id, "room_flag_changed", f"flag:{r.id}:{body.flag}:{r.version}",
                         {"room_id": r.id, "flag": body.flag, "on": body.on}, by=str(me.user_id)):  # fmt: skip
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")


class ArrivalIn(BaseModel):
    at: str | None = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")  # "HH:MM" hotel time; None clears it


@router.post("/rooms/{room_id}/arrival", status_code=204)
def set_arrival(room_id: uuid.UUID, body: ArrivalIn, me: Me = Depends(require("manager", "supervisor", "front_desk"))) -> None:
    """Event arrival_time_set: when the next guest is expected (a time only, no name). Not a status change, so the front
    desk may do it. The Orchestrator saves it with a history row; a sooner guest's room is cleaned sooner (ORDER)."""
    with hotel_tx(me.hotel_id) as c:
        # Today at HH:MM, or tomorrow if that is over 12 hours ago (00:30 typed at 22:00 means tonight, not last night).
        # ponytail: a time 1-12 hours ago stays today (the guest is already due); a date picker if hotels need days ahead.
        r = c.execute(text("SELECT r.id, r.version, x.at + CASE WHEN x.at < now() - interval '12 hours' THEN interval '1 day' "
                           "ELSE interval '0' END AS at FROM rooms r JOIN hotels h ON h.id = r.hotel_id, LATERAL (SELECT "
                           "((now() AT TIME ZONE h.time_zone)::date + CAST(:t AS time)) AT TIME ZONE h.time_zone AS at) x "
                           "WHERE r.id = :r"),
                      {"r": room_id, "t": body.at}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if not add_event(c, me.hotel_id, "arrival_time_set", f"arrival:{r.id}:{r.version}",
                         {"room_id": r.id, "at": r.at and r.at.isoformat()}, by=str(me.user_id)):  # fmt: skip
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")


# Step 2: damage report. Agent #4 already reads repair_requested / repair_done (rule R4: a blocking repair takes Ready away).
# A pick list and no free-text note, so no guest data is ever saved (like RUSH_REASONS).
# ponytail: no photo, no AI triage, one open/closed repair switch per room (as agent #4); per-issue repairs come with agent #6.
DAMAGE_ITEMS = ("leak", "broken_furniture", "electrical", "bathroom_fixture", "window_or_door", "appliance", "stain_or_tear", "other")
# The room's repair reports with no repair_done after them (same order as agent #4).
OPEN_REPAIRS = ("SELECT e.id, e.payload, e.created_at FROM events_outbox e WHERE e.hotel_id = r.hotel_id "
                "AND e.event_name = 'repair_requested' AND e.payload->>'room_id' = r.id::text AND NOT EXISTS (SELECT 1 "
                "FROM events_outbox d WHERE d.hotel_id = e.hotel_id AND d.event_name = 'repair_done' "
                "AND d.payload->>'room_id' = e.payload->>'room_id' AND (d.created_at, d.id) > (e.created_at, e.id))")


class DamageIn(BaseModel):
    item: Literal[DAMAGE_ITEMS]
    blocks_room: bool = True  # True: no guest can use the room until it is fixed


@router.post("/rooms/{room_id}/damage", status_code=204)
def report_damage(room_id: uuid.UUID, body: DamageIn,
                  me: Me = Depends(require("manager", "supervisor", "staff", "maintenance"))) -> None:  # fmt: skip
    """Event repair_requested: agent #4 takes Ready away if it blocks the room. A cleaner reports only a room they hold.
    The same item, reported again before the repair is done, is refused (ALREADY_REPORTED)."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text(f"SELECT r.id FROM rooms r WHERE r.id = :r {MINE if me.role == 'staff' else ''} FOR UPDATE OF r"),
                      {"r": room_id, "u": me.user_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if not request_repair(c, me.hotel_id, r.id, body.item, body.blocks_room, by=str(me.user_id)):
            raise fail(409, "ALREADY_REPORTED", "This damage is already reported.")


def request_repair(c, hotel_id, room_id, item, blocks_room, by) -> bool:
    """Event repair_requested for a room the caller has locked (FOR UPDATE). Also used by the guest QR page.
    False if the same repair is still open: the key holds the room's newest repair_done, so it is new again after one."""
    done = c.execute(text("SELECT d.id FROM events_outbox d WHERE d.hotel_id = :h AND d.event_name = 'repair_done' "
                          "AND d.payload->>'room_id' = :r ORDER BY d.created_at DESC, d.id DESC LIMIT 1"),
                     {"h": hotel_id, "r": str(room_id)}).scalar()  # fmt: skip
    return add_event(c, hotel_id, "repair_requested", f"damage:{room_id}:{item}:{blocks_room}:{done}",
                     {"room_id": room_id, "item": item, "blocks_room": blocks_room}, by=by)  # fmt: skip


@router.post("/rooms/{room_id}/repair-done", status_code=204)
def repair_done(room_id: uuid.UUID, me: Me = Depends(require("manager", "maintenance"))) -> None:
    """Event repair_done: closes every open repair of the room. The room turns Dirty and gets a new cleaning task (#2, #1),
    so it is Ready again only after a cleaner and the usual checks."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text(f"SELECT r.id, (SELECT o.id FROM ({OPEN_REPAIRS}) o ORDER BY o.created_at DESC, o.id DESC LIMIT 1) "
                           "AS open_id FROM rooms r WHERE r.id = :r FOR UPDATE OF r"), {"r": room_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if r.open_id is None:
            raise fail(409, "WRONG_STATE", "This room has no open repair.")
        if not add_event(c, me.hotel_id, "repair_done", f"repair_done:{r.open_id}", {"room_id": r.id}, by=str(me.user_id)):
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")


@router.get("/repairs")
def open_repairs(me: Me = Depends(require("manager", "supervisor", "maintenance"))) -> list[dict]:
    """Open repairs, oldest first. A report with blocks_room missing counts as blocking (as agent #4)."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text("SELECT o.id, r.id AS room_id, r.number, r.floor, o.payload->>'item' AS item, "
                              "o.payload->>'blocks_room' IS DISTINCT FROM 'false' AS blocks_room, o.created_at AS reported_at "
                              f"FROM rooms r CROSS JOIN LATERAL ({OPEN_REPAIRS}) o ORDER BY o.created_at, o.id")).mappings()  # fmt: skip
        return [dict(x) for x in rows]
