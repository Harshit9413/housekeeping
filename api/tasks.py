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
from types import SimpleNamespace
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from api.auth import NO_NUL, Me, audit, fail, require
from db import hotel_tx
from db.events import add_event
from db.jobs import add_job
from db.models import MINIBAR_ITEMS
from db.photos import SLOTS, current_photos
from db.rooms import ARRIVAL, BY_HAND, OCCUPANCY, OUT, STATUS, STAY_DONE, TO_INSPECT
from worker.agents import a02_priority
from worker.agents.a01_assignment import BLOCKED, HELD, LOAD, TODAY

router = APIRouter(prefix="/api/v1")

# P3-T02: the fixed checklist, as (id, must-do). Words are in the screen's language file.
# Restocking is its own tick (readiness rule R6), not a must-do: an unticked restock keeps the room Not ready.
CHECKLIST = (("bed", True), ("bathroom", True), ("towels", True), ("floor", True), ("bin", True), ("dust", False))
MUST = {i for i, must in CHECKLIST if must}
FLAGS = ("vip", "early_arrival", "late_checkout", "dnd", "refused_service", "make_up_room")
GREEN = "coalesce(r.green_on = (SELECT (now() AT TIME ZONE hz.time_zone)::date FROM hotels hz WHERE hz.id = r.hotel_id), false) AS green"
ROOM = "r.number, r.floor, " + ", ".join(f"r.{f}" for f in FLAGS) + f", {GREEN}, {OUT} AS out"  # green: the guest skips cleaning today
JOIN = "JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
ORDER = f"ORDER BY t.priority NULLS LAST, {ARRIVAL} NULLS LAST, r.floor, length(r.number), r.number"  # sooner guest first
INSPECTORS = ("supervisor", "manager")
# ponytail: the type follows the room now: guest still in = stayover, else departure.
# pickup / deep clean come with a real cleaning_type column (DATA_MODEL, LATER).
TYPE = "CASE WHEN r.occupancy = 'occupied' THEN 'stayover' ELSE 'departure' END AS cleaning_type"


class PassIn(BaseModel):
    reason: str = Field(default="", max_length=200, pattern=NO_NUL)  # needed when the AI photo check said FAIL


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
    """S-03: rooms waiting for Pass or Fail, by the rule the Room board and the Dashboard count with (db.rooms.TO_INSPECT)."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text(f"SELECT t.id, t.priority_reason, {ROOM}, s.display_name AS cleaner, "
                              f"r.condition = 'inspected' AS passed, d.photos, {AI} AS ai FROM tasks t {JOIN}CROSS JOIN LATERAL ({LAST_DONE}) d "
                              f"WHERE {NEWEST} AND {TO_INSPECT} {ORDER}")).mappings()  # fmt: skip
        return [dict(r) for r in rows]


@router.get("/inspections/needed")
def inspection_needed(me: Me = Depends(require(*INSPECTORS))) -> dict:
    """Is the rule "Supervisor must inspect the room" (R3) on? Off: Rooms to inspect says so. No rule set counts as on, as in rules.check_ready."""
    with hotel_tx(me.hotel_id) as c:
        on = c.execute(text("SELECT rules->>'R3' <> 'false' FROM readiness_rule_sets WHERE hotel_id = :h ORDER BY version DESC LIMIT 1"),
                       {"h": me.hotel_id}).scalar()  # fmt: skip
    return {"needed": on is not False}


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
# Dirty, nobody has it and not Out of service: what the Room board calls "No cleaner yet" and what Assign rooms must list.
# A room without an open task counts too.
NEEDS_CLEANER = f"(r.condition = 'dirty' AND NOT {OUT} AND (t.id IS NULL OR t.status = 'ready' OR t.staff_id IS NULL))"
# An Out of service room: website stays, now or later, that somebody must look at. They are never cancelled or moved here.
BOOKED = (f"CASE WHEN {OUT} THEN (SELECT count(*) FROM website_requests w WHERE w.hotel_id = r.hotel_id AND r.id = ANY(w.room_ids) "
          f"AND w.cancelled_at IS NULL AND w.leave > {TODAY}) ELSE 0 END")
# Late: the guest's arrival time comes before the room's ready time. No ready time yet (nobody has the room): late
# within this many minutes of the arrival. ponytail: a fixed margin, per-hotel setting if managers ask.
LATE_MARGIN_MINUTES = 60
ARRIVAL_DAY = f"(({ARRIVAL} AT TIME ZONE h.time_zone)::date - {TODAY})"  # -1 yesterday, 0 today, 1 tomorrow (never late), in hotel time
RUSH_REASONS = ("guest_waiting", "early_arrival", "vip_arrival")  # a pick list, so no guest name is ever saved


@router.get("/rooms")
def rooms(me: Me = Depends(require("manager", "supervisor", "front_desk"))) -> dict:
    """M-01 and F-01: every room with its newest task (open, or Ready from #4), a code-only ready time, the next guest's
    arrival time and "late" (that guest would wait), and how many rooms are in each condition. condition = the main status (Out of service first);
    cleaning = the cleaning status kept under a repair, null when the room was closed by hand. task_status is null when nothing is waiting,
    also after a cleaning with the guest in. The front desk never sees who cleans (PERMISSIONS: no staff data for front desk)."""
    with hotel_tx(me.hotel_id) as c:
        rows = [dict(r) for r in c.execute(text(
            f"SELECT r.id, {ROOM}, {OCCUPANCY} AS occupancy, {STATUS} AS condition, CASE WHEN NOT {BY_HAND} THEN r.condition END AS cleaning, "
            f"{NEEDS_CLEANER} AS needs_cleaner, {BOOKED} AS booked, coalesce({TO_INSPECT}, false) AS to_inspect, t.id AS task_id, "
            f"CASE WHEN NOT {STAY_DONE} THEN t.status END AS task_status, t.staff_id, s.display_name AS cleaner, "
            f"q.n * {MINUTES_PER_ROOM} AS ready_in_minutes, coalesce(t.priority = 0 AND t.status <> 'ready', false) AS rushed, "
            f"{ARRIVAL} AS arrival_at, to_char({ARRIVAL} AT TIME ZONE h.time_zone, 'HH24:MI') AS arrival_time, {ARRIVAL_DAY} AS arrival_day, "
            f"coalesce({ARRIVAL_DAY} <= 0 AND t.status IS DISTINCT FROM 'ready' AND NOT (t.id IS NULL AND r.condition = 'inspected') "
            f"AND now() + interval '1 minute' * "
            f"coalesce(q.n * {MINUTES_PER_ROOM}, {LATE_MARGIN_MINUTES}) > {ARRIVAL}, false) AS late "
            "FROM rooms r JOIN hotels h ON h.id = r.hotel_id LEFT JOIN LATERAL (SELECT * FROM tasks t WHERE t.hotel_id = r.hotel_id AND t.room_id = r.id "
            "ORDER BY t.id DESC LIMIT 1) t ON true "  # task ids are uuidv7: newest last
            "LEFT JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
            f"LEFT JOIN ({QUEUE}) q ON q.id = t.id WHERE NOT r.turned_off "
            "ORDER BY r.floor, length(r.number), r.number"), {"h": me.hotel_id}).mappings()]  # fmt: skip
    if me.role == "front_desk":
        for r in rows:
            r["cleaner"] = r["staff_id"] = r["task_id"] = None
    return {"rooms": rows, "counts": Counter(r["condition"] for r in rows)}


@router.get("/staff/workload")
def workload(me: Me = Depends(require(*INSPECTORS))) -> list[dict]:
    """Cleaners on shift today: rooms given (open + finished today) of their limit, and their shift in hotel time."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            "SELECT x.id, x.name, x.n AS rooms, coalesce(x.lim, 0) AS max_rooms, "
            "to_char(min(sh.starts_at AT TIME ZONE h.time_zone), 'HH24:MI') AS starts, "
            "to_char(max(sh.ends_at AT TIME ZONE h.time_zone), 'HH24:MI') AS ends "
            f"FROM ({LOAD}) x JOIN hotels h ON h.id = :h JOIN shifts sh ON sh.hotel_id = :h AND sh.staff_id = x.id "
            f"AND sh.shift_date = {TODAY} AND sh.status <> 'absent' GROUP BY x.id, x.name, x.n, x.lim ORDER BY x.name, x.id"),
            {"h": me.hotel_id}).mappings()]  # fmt: skip


class AssignIn(BaseModel):
    task_ids: list[uuid.UUID] = Field(default=[], max_length=50)
    room_ids: list[uuid.UUID] = Field(default=[], max_length=50)  # dirty rooms that have no open task yet: they get one
    staff_id: uuid.UUID

    @model_validator(mode="after")
    def some(self):
        if not self.task_ids and not self.room_ids:
            raise ValueError("no room")
        return self


@router.post("/tasks/assign", status_code=204)
def assign(body: AssignIn, me: Me = Depends(require(*INSPECTORS))) -> None:
    """A supervisor gives or moves rooms to one cleaner: all of them or none. Only rooms nobody has started.
    The same rules as agent #1: on shift today, never over the limit, no blocked or held room."""
    h, ids = {"h": me.hotel_id}, set(body.task_ids)
    with hotel_tx(me.hotel_id) as c:
        # Agent #1's own lock, so a run at the same moment cannot push this cleaner over the limit.
        c.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"agent:#1:{me.hotel_id}"})
        if not c.execute(text("SELECT 1 FROM staff WHERE hotel_id = :h AND id = :s"), h | {"s": body.staff_id}).first():
            raise fail(404, "NOT_FOUND", "Cleaner not found.")
        try:  # never wait: the worker may hold the room or the task (agent #2) and be waiting for the lock above
            bare = c.execute(text("SELECT r.id, r.condition FROM rooms r WHERE r.hotel_id = :h AND r.id = ANY(:rooms) ORDER BY r.id FOR UPDATE NOWAIT"),
                             h | {"rooms": list(set(body.room_ids))}).all()  # fmt: skip
            if len(bare) != len(set(body.room_ids)):
                raise fail(404, "NOT_FOUND", "Room not found.")
            if any(r.condition != "dirty" for r in bare):
                raise fail(409, "CANNOT_MOVE", "A started, finished or blocked room cannot be moved.")
            for r in bare:  # agent #2's own rule, so there is still one open task per room
                ids.add(uuid.UUID(a02_priority.run(c, me.hotel_id, SimpleNamespace(payload={"room_id": r.id}))[1]["task_id"]))
            rows = c.execute(text(f"SELECT t.id, t.room_id, t.staff_id, t.status, ({BLOCKED} OR {HELD}) AS held FROM tasks t "
                                  "JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id "
                                  "WHERE t.hotel_id = :h AND t.id = ANY(:ids) ORDER BY t.id FOR UPDATE OF t NOWAIT"),
                             h | {"ids": list(ids)}).all()  # fmt: skip
        except OperationalError as e:
            if e.orig.sqlstate != "55P03":  # lock_not_available
                raise
            raise fail(409, "TRY_AGAIN", "One of these rooms is being changed right now. Try again.") from None
        if len(rows) != len(ids):
            raise fail(404, "NOT_FOUND", "Task not found.")
        if any(t.held or t.status not in ("pending", "assigned") for t in rows):
            raise fail(409, "CANNOT_MOVE", "A started, finished or blocked room cannot be moved.")
        who = c.execute(text(f"SELECT n, lim FROM ({LOAD}) x WHERE id = :s"), h | {"s": body.staff_id}).first()
        if who is None:
            raise fail(409, "NOT_ON_SHIFT", "This cleaner is not on shift today.")
        new = [t for t in rows if t.staff_id != body.staff_id]
        if who.n + len(new) > (who.lim or 0):
            raise fail(409, "CLEANER_FULL", "This cleaner would have too many rooms.")
        for t in new:
            c.execute(text("UPDATE tasks SET status = 'assigned', staff_id = :s, assign_reason = :why, updated_at = now(), "
                           "updated_by = :by WHERE hotel_id = :h AND id = :t"),
                      h | {"s": body.staff_id, "t": t.id, "by": str(me.user_id), "why": f"moved by the {me.role}"})  # fmt: skip
            # The record of who moved what. No route in the Orchestrator: nothing else has to happen.
            add_event(c, me.hotel_id, "task_moved", f"moved:{t.id}:{uuid.uuid4()}",
                      {"room_id": t.room_id, "task_id": str(t.id), "from_staff_id": t.staff_id and str(t.staff_id),
                       "to_staff_id": str(body.staff_id)}, by=str(me.user_id))  # fmt: skip


RUSHERS = ("manager", "supervisor", "front_desk")  # who may add a rush may also remove it


class RushIn(BaseModel):
    reason: Literal[RUSH_REASONS]


@router.post("/rooms/{room_id}/rush", status_code=204)
def rush(room_id: uuid.UUID, body: RushIn, me: Me = Depends(require(*RUSHERS))) -> None:
    """F-02 "Rush this room": event rush_requested; agent #2 puts the room's open task first. Once per task,
    and once more after each "Remove rush". The event keeps who did it."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("SELECT r.id, t.id AS task_id, t.priority FROM rooms r LEFT JOIN tasks t ON t.hotel_id = r.hotel_id "
                           "AND t.room_id = r.id AND t.status <> 'ready' WHERE r.id = :r"), {"r": room_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if r.task_id is None:
            raise fail(409, "NOTHING_TO_RUSH", "This room is not waiting for cleaning.")
        n = times(c, me, "rush_removed", r.task_id)
        if r.priority == a02_priority.RUSH or not add_event(c, me.hotel_id, "rush_requested", f"rush:{r.task_id}" + (f":{n}" if n else ""),
                         {"room_id": r.id, "task_id": str(r.task_id), "reason": body.reason}, by=str(me.user_id)):  # fmt: skip
            raise fail(409, "ALREADY_RUSHED", "This room is already rushed.")


def times(c, me: Me, event, task_id) -> int:
    return c.execute(text("SELECT count(*) FROM events_outbox WHERE hotel_id = :h AND event_name = :n AND payload->>'task_id' = :t"),
                     {"h": me.hotel_id, "n": event, "t": str(task_id)}).scalar()  # fmt: skip


@router.delete("/rooms/{room_id}/rush", status_code=204)
def unrush(room_id: uuid.UUID, me: Me = Depends(require(*RUSHERS))) -> None:
    """"Remove rush": event rush_removed; agent #2 gives the task its normal priority again. Cleaner, arrival time and status stay."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("SELECT r.id, t.id AS task_id, t.priority FROM rooms r LEFT JOIN tasks t ON t.hotel_id = r.hotel_id "
                           "AND t.room_id = r.id AND t.status <> 'ready' WHERE r.id = :r"), {"r": room_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        # One removal per rush: two people pressing at once are one removal, by the first of them.
        if r.priority != a02_priority.RUSH or not add_event(
                c, me.hotel_id, "rush_removed", f"unrush:{r.task_id}:{times(c, me, 'rush_requested', r.task_id)}",
                {"room_id": r.id, "task_id": str(r.task_id)}, by=str(me.user_id)):  # fmt: skip
            raise fail(409, "NOT_RUSHED", "This room is not rushed.")


UNDO = "interval '35 seconds'"  # the screen offers it for 30; the rest is for a slow phone
# A checkout that nobody took back (e = events_outbox)
CHECKED_OUT = ("e.hotel_id = :h AND e.event_name = 'pms.checkout' AND NOT EXISTS (SELECT 1 FROM events_outbox un WHERE un.hotel_id = e.hotel_id "
               "AND un.event_name = 'checkout_undone' AND un.payload->>'checkout_id' = e.id::text)")


@router.post("/rooms/{room_id}/checkout", status_code=204)
def checkout(room_id: uuid.UUID, me: Me = Depends(require("manager"))) -> None:
    """"Guest checked out": the same event the PMS would send, so agents #2 and #1 make and give out the task.
    The guest's website booking is checked out in the same step, once every room of it is.
    before = what the worker is about to clear, so that Undo can put it back."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("SELECT id, occupancy, version, dnd, refused_service, green_on FROM rooms WHERE id = :r FOR UPDATE"), {"r": room_id}).first()
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if r.occupancy == "vacant":
            raise fail(409, "ALREADY_VACANT", "This room has no guest.")
        task = c.execute(text("SELECT id::text, status, staff_id::text, priority, priority_reason, assign_reason FROM tasks "
                              "WHERE hotel_id = :h AND room_id = :r AND status <> 'ready'"), {"h": me.hotel_id, "r": room_id}).mappings().first()  # fmt: skip
        before = {"dnd": r.dnd, "refused_service": r.refused_service, "green_on": r.green_on and r.green_on.isoformat(), "task": task and dict(task)}
        if not add_event(c, me.hotel_id, "pms.checkout", f"checkout:{r.id}:{r.version}", {"room_id": r.id, "before": before}, by=str(me.user_id)):
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")  # a double click before the worker ran
        audit(c, me.hotel_id, "room_checked_out", r.id, {}, "user", str(me.user_id), table="rooms")
        # The stay this guest is in: the newest check-in of the room, unless that guest had left already (an old booking stays as it is).
        # The lock comes before the look at the other rooms: two last rooms checked out at once must see each other.
        b = c.execute(text("SELECT id, room_ids, checked_in_at FROM website_requests WHERE hotel_id = :h AND :r = ANY(room_ids) "
                           "AND checked_in_at IS NOT NULL ORDER BY checked_in_at DESC LIMIT 1 FOR UPDATE"), {"h": me.hotel_id, "r": room_id}).first()  # fmt: skip
        if b is None:
            return
        left = dict(c.execute(text(f"SELECT e.payload->>'room_id', count(*) FROM events_outbox e WHERE {CHECKED_OUT} AND e.created_at > :t "
                                   "AND e.payload->>'room_id' = ANY(:ids) GROUP BY 1"),
                              {"h": me.hotel_id, "t": b.checked_in_at, "ids": [str(i) for i in b.room_ids]}).all())  # fmt: skip
        if left.get(str(room_id)) == 1 and len(left) == len(set(b.room_ids)):
            c.execute(text("UPDATE website_requests SET checked_out_at = now(), updated_at = now(), updated_by = :u WHERE hotel_id = :h AND id = :b"),
                      {"h": me.hotel_id, "b": b.id, "u": str(me.user_id)})  # fmt: skip
            audit(c, me.hotel_id, "website_booking_checked_out", b.id, {"checked_out": True}, "user", str(me.user_id), table="website_requests")


@router.post("/rooms/{room_id}/checkout/undo", status_code=204)
def undo_checkout(room_id: uuid.UUID, me: Me = Depends(require("manager"))) -> None:
    """The wrong room was checked out: the guest is back in it, with their booking, requests and signs (worker/orchestrator.py).
    Only for a short time, and not when a cleaner has started or a new guest is checked in."""
    with hotel_tx(me.hotel_id) as c:
        if c.execute(text("SELECT 1 FROM rooms WHERE id = :r FOR UPDATE"), {"r": room_id}).first() is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        h = {"h": me.hotel_id, "r": str(room_id)}
        e = c.execute(text(f"SELECT e.id, e.created_at, e.payload->'before'->'task'->>'status' AS task, e.created_at > now() - {UNDO} AS fresh "
                           f"FROM events_outbox e WHERE {CHECKED_OUT} AND e.payload->>'room_id' = :r ORDER BY e.id DESC LIMIT 1"), h).first()  # fmt: skip
        if e is None or not e.fresh:
            raise fail(409, "UNDO_TOO_LATE", "It is too late to undo this checkout.")
        if c.execute(text("SELECT 1 FROM events_outbox WHERE hotel_id = :h AND event_name = 'pms.checkin' AND payload->>'room_id' = :r "
                          "AND created_at > :t"), h | {"t": e.created_at}).first():  # fmt: skip
            raise fail(409, "NEW_GUEST", "A new guest is checked in to this room.")
        now = c.execute(text("SELECT status FROM tasks WHERE hotel_id = :h AND room_id = CAST(:r AS uuid) ORDER BY id DESC LIMIT 1 FOR UPDATE"), h).scalar()
        if now in ("cleaning", "inspecting") and now != e.task:  # a stay-over cleaning that was already going on does not count
            raise fail(409, "CLEANING_STARTED", "A cleaner has already started in this room.")
        add_event(c, me.hotel_id, "checkout_undone", f"checkout_undone:{e.id}", {"room_id": room_id, "checkout_id": str(e.id)}, by=str(me.user_id))
        audit(c, me.hotel_id, "room_checkout_undone", room_id, {}, "user", str(me.user_id), table="rooms")
        for b in c.execute(text("UPDATE website_requests SET checked_out_at = NULL, updated_at = now(), updated_by = :u "
                                "WHERE hotel_id = :h AND CAST(:r AS uuid) = ANY(room_ids) AND checked_out_at = :t RETURNING id"),
                           h | {"u": str(me.user_id), "t": e.created_at}).scalars():  # fmt: skip
            audit(c, me.hotel_id, "website_booking_checked_out", b, {"checked_out": False}, "user", str(me.user_id), table="website_requests")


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
                           f"AND t.room_id = r.id AND t.status <> 'ready' AND NOT {STAY_DONE}) AS open FROM rooms r WHERE r.id = :r FOR UPDATE OF r"),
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
    at: str | None = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")  # "HH:MM" hotel time; None clears it
    tomorrow: bool = Field(default=False, strict=True)  # the person was told that the time has passed today


@router.post("/rooms/{room_id}/arrival", status_code=204)
def set_arrival(room_id: uuid.UUID, body: ArrivalIn, me: Me = Depends(require("manager", "supervisor", "front_desk"))) -> None:
    """Event arrival_time_set: when the next guest is expected (a time only, no name). Not a status change, so the front
    desk may do it. The Orchestrator saves it with a history row; a sooner guest's room is cleaned sooner (ORDER)."""
    with hotel_tx(me.hotel_id) as c:
        # The next HH:MM on the hotel's clock. When that is not today the person says so first: nobody means it without knowing.
        # ponytail: today or tomorrow only; a date picker if hotels need days ahead.
        r = c.execute(text("SELECT r.id, r.version, x.passed, ((x.day + x.passed::int + CAST(:t AS time)) AT TIME ZONE h.time_zone) AS at "
                           "FROM rooms r JOIN hotels h ON h.id = r.hotel_id, LATERAL (SELECT n.now::date AS day, "
                           "coalesce(CAST(:t AS time) < date_trunc('minute', n.now)::time, false) AS passed "
                           "FROM (SELECT now() AT TIME ZONE h.time_zone AS now) n) x WHERE r.id = :r"),
                      {"r": room_id, "t": body.at}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if r.passed and not body.tomorrow:
            raise fail(409, "TIME_PASSED", "This time has already passed today.")
        if not add_event(c, me.hotel_id, "arrival_time_set", f"arrival:{r.id}:{r.version}",
                         {"room_id": r.id, "at": r.at and r.at.isoformat()}, by=str(me.user_id)):  # fmt: skip
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")
