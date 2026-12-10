"""P3-T20 (simple POC, D-025): the calls behind the cleaner, supervisor and manager screens. Code only, no AI.

Cleaner (phone): my rooms, one room with its checklist, Start, Finish.
Supervisor: rooms waiting for inspection, Pass, Fail (a person decides; no AI, P3-T18).
Manager: every room with counts by condition, and "Guest checked out" (stands in for the PMS, owner's rule).
A person's action is saved as an event; the Orchestrator then changes the room and runs agents #1 #2 #4.
Only agent #4 ever sets Ready (safety rule 3). Another hotel's task or room is never seen (hotel walls): 404.
"""

import uuid
from collections import Counter

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text

from api.auth import Me, fail, require
from db import hotel_tx
from db.events import add_event

router = APIRouter(prefix="/api/v1")

# P3-T02: the fixed checklist, as (id, must-do). Words are in the screen's language file.
# Restocking is its own tick (readiness rule R6), not a must-do: an unticked restock keeps the room Not ready.
CHECKLIST = (("bed", True), ("bathroom", True), ("towels", True), ("floor", True), ("bin", True), ("dust", False))
MUST = {i for i, must in CHECKLIST if must}
FLAGS = ("vip", "early_arrival", "late_checkout", "dnd", "refused_service", "make_up_room")
ROOM = "r.number, r.floor, " + ", ".join(f"r.{f}" for f in FLAGS)
JOIN = "JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
ORDER = "ORDER BY t.priority NULLS LAST, r.floor, length(r.number), r.number"
INSPECTORS = ("supervisor", "manager")
# ponytail: every POC task comes from a checkout, so the cleaning type is always "departure";
# stayover / pickup / deep clean come with the cleaning_type column (DATA_MODEL, LATER).
TYPE = {"cleaning_type": "departure"}


class FinishIn(BaseModel):
    done: list[str] = Field(default=[], max_length=len(CHECKLIST))  # ticked checklist ids
    restocked: bool = False


def my_task(c, me: Me, task_id):
    """The cleaner's own task, locked. Someone else's task (or another hotel's) is 404, the same as a missing one."""
    row = c.execute(text(f"SELECT t.id, t.room_id, t.status, t.priority, t.priority_reason, {ROOM}, r.version "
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
        rows = c.execute(text(f"SELECT t.id, t.status, t.priority, t.priority_reason, {ROOM} FROM tasks t {JOIN}"
                              f"WHERE s.user_id = :u AND t.status IN ('assigned', 'cleaning') {ORDER}"),
                         {"u": me.user_id}).mappings()  # fmt: skip
        return [dict(r) | TYPE for r in rows]


@router.get("/tasks/{task_id}")
def one_room(task_id: uuid.UUID, me: Me = Depends(require("staff"))) -> dict:
    """E-02: one of my rooms with the fixed checklist."""
    with hotel_tx(me.hotel_id) as c:
        row = dict(my_task(c, me, task_id))
    del row["version"], row["room_id"]
    return row | TYPE | {"checklist": [{"id": i, "must": m} for i, m in CHECKLIST]}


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
    with hotel_tx(me.hotel_id) as c:
        t = my_task(c, me, task_id)
        if t["status"] != "cleaning":
            raise fail(409, "WRONG_STEP", "Press Start first.")
        if MUST - done:
            raise fail(409, "CHECKLIST_OPEN", "Tick every must-do item first.")
        set_status(c, t["id"], "inspecting", me)
        # The room version goes up on every room change, so each cleaning round (after a Fail) gets its own key.
        add_event(c, me.hotel_id, "cleaning_done", f"{t['id']}:done:{t['version']}",
                  {"room_id": t["room_id"], "task_id": str(t["id"]), "checklist_ids": sorted(done),
                   "checklist_ok": True, "restock_ok": body.restocked}, by=str(me.user_id))  # fmt: skip


@router.get("/inspections")
def to_inspect(me: Me = Depends(require(*INSPECTORS))) -> list[dict]:
    """S-03: rooms cleaned (condition Clean) whose task is still open = waiting for a Pass or a Fail."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text(f"SELECT t.id, t.priority_reason, {ROOM}, s.display_name AS cleaner FROM tasks t {JOIN}"
                              f"WHERE t.status <> 'ready' AND r.condition = 'clean' {ORDER}")).mappings()  # fmt: skip
        return [dict(r) for r in rows]


def inspect(task_id, me: Me, passed: bool) -> None:
    with hotel_tx(me.hotel_id) as c:
        t = c.execute(text("SELECT t.id, t.room_id FROM tasks t JOIN rooms r ON r.hotel_id = t.hotel_id AND r.id = t.room_id "
                           "WHERE t.id = :t AND t.status <> 'ready' AND r.condition = 'clean' FOR UPDATE OF t, r"),
                      {"t": task_id}).first()  # fmt: skip
        if t is None:
            raise fail(404, "NOT_FOUND", "No room waiting for inspection.")
        done = c.execute(text("SELECT id, payload->>'restock_ok' AS restock FROM events_outbox WHERE event_name = 'cleaning_done' "
                              "AND payload->>'task_id' = :t ORDER BY created_at DESC, id DESC LIMIT 1"), {"t": str(t.id)}).first()  # fmt: skip
        if done is None:  # the room is Clean, but not through this task's Finish
            raise fail(404, "NOT_FOUND", "No room waiting for inspection.")
        done_id = done.id
        # ISS-044 (owner): no Pass while restocking is open, or agent #4 (R6) would leave the room stuck at Not ready.
        if passed and done.restock != "true":
            raise fail(409, "RESTOCK_OPEN", "Restocking is not done. Fail the room so the cleaner can restock.")
        # One inspection per cleaning: a second Pass or Fail on the same cleaning is refused.
        name = "inspection_passed" if passed else "inspection_failed"
        if not add_event(c, me.hotel_id, name, f"inspection:{done_id}", {"room_id": t.room_id, "task_id": str(t.id)},
                         by=str(me.user_id)):  # fmt: skip
            raise fail(409, "ALREADY_INSPECTED", "This cleaning was already inspected.")


@router.post("/tasks/{task_id}/pass", status_code=204)
def pass_(task_id: uuid.UUID, me: Me = Depends(require(*INSPECTORS))) -> None:
    inspect(task_id, me, True)


@router.post("/tasks/{task_id}/fail", status_code=204)
def fail_(task_id: uuid.UUID, me: Me = Depends(require(*INSPECTORS))) -> None:
    inspect(task_id, me, False)


@router.get("/rooms")
def rooms(me: Me = Depends(require("manager"))) -> dict:
    """M-01: every room with its newest task (open, or Ready from #4), and how many rooms are in each condition."""
    with hotel_tx(me.hotel_id) as c:
        rows = [dict(r) for r in c.execute(text(
            f"SELECT r.id, {ROOM}, r.occupancy, r.condition, t.status AS task_status, s.display_name AS cleaner FROM rooms r "
            "LEFT JOIN LATERAL (SELECT * FROM tasks t WHERE t.hotel_id = r.hotel_id AND t.room_id = r.id "
            "ORDER BY t.id DESC LIMIT 1) t ON true "  # task ids are uuidv7: newest last
            "LEFT JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
            "ORDER BY r.floor, length(r.number), r.number")).mappings()]  # fmt: skip
    return {"rooms": rows, "counts": Counter(r["condition"] for r in rows)}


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
