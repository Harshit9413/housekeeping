"""Repairs: someone reports a problem in a room, a free maintenance person gets it at once (the manager can change who),
they fix it and take a photo, the supervisor or the manager checks the work. The AI (agent #6) only advises on the photo.

One row per problem in `repairs`. The events repair_requested and repair_done are still sent: agent #4 takes Ready away
while a blocking repair is open (rule R4), and after the last one the room turns Dirty and gets a new cleaning task.
ponytail: no AI triage of new reports; add it to agent #6 when needed.
"""

import hashlib
import os
import uuid
from typing import Literal

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel
from sqlalchemy import text

from api.auth import Me, fail, require
from api.photos import DECODE, MAX_PHOTO, clean
from api.tasks import INSPECTORS, MINE
from db import hotel_tx
from db.events import add_event
from db.jobs import add_job
from db.models import REPAIR_ITEMS
from db.photos import photo_path

router = APIRouter(prefix="/api/v1")

STATUS = "CASE WHEN p.started_at IS NOT NULL THEN 'fixing' WHEN p.staff_id IS NOT NULL THEN 'assigned' ELSE 'new' END AS status"
# An open report of the guest who is in the room now: what the guest page lists. The same words again are refused; another problem is not.
GUEST_OPEN = "p.guest_now AND p.fixed_at IS NULL"
JOB = f"p.id, p.room_id, r.number, r.floor, p.item, p.blocks_room, p.details, p.redo, p.created_at AS reported_at, {STATUS}"
JOB += (", CASE WHEN p.created_by <> 'guest' THEN coalesce((SELECT w.display_name FROM users w "
        "WHERE w.hotel_id = p.hotel_id AND w.id::text = p.created_by), '?') END AS reported_by")  # null = the guest
FROM = "FROM repairs p JOIN rooms r ON r.hotel_id = p.hotel_id AND r.id = p.room_id "
MY_STAFF = "(SELECT s.id FROM staff s WHERE s.user_id = :u AND s.staff_kind = 'maintenance' AND s.is_active ORDER BY s.id LIMIT 1)"
# The photos of a repair since its last Start (the photos of the person who had it before do not count)
PHOTOS = "photos f WHERE f.hotel_id = p.hotel_id AND f.repair_id = p.id AND f.created_at >= p.started_at"
MAX_PHOTOS = 10  # per repair


class DamageIn(BaseModel):
    item: Literal[REPAIR_ITEMS]
    blocks_room: bool = True  # True: no guest can use the room until it is fixed


class AssignIn(BaseModel):
    staff_id: uuid.UUID


class CheckIn(BaseModel):
    good: bool  # False: not fixed, the job goes back to the same person


@router.post("/rooms/{room_id}/damage", status_code=204)
def report_damage(room_id: uuid.UUID, body: DamageIn,
                  me: Me = Depends(require("manager", "supervisor", "staff", "maintenance"))) -> None:  # fmt: skip
    """A cleaner reports only a room they hold. The same item, reported again before it is fixed, is refused."""
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text(f"SELECT r.id FROM rooms r WHERE r.id = :r {MINE if me.role == 'staff' else ''} FOR UPDATE OF r"),
                      {"r": room_id, "u": me.user_id}).first()  # fmt: skip
        if r is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        if not request_repair(c, me.hotel_id, r.id, body.item, body.blocks_room, by=str(me.user_id)):
            raise fail(409, "ALREADY_REPORTED", "This damage is already reported.")


def give_waiting(c, hotel_id) -> None:
    """Gives the waiting repairs to the free maintenance people, one each: rooms closed to guests first, then the oldest.
    The person free the longest is first. Nobody free: the repair waits. Runs after every change that can free a person.
    ponytail: free = no open repair; maintenance people have no work hours in the app. Add shifts here if they get them."""
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"repairs:{hotel_id}"})  # two reports, two people
    # SKIP LOCKED: whoever holds such a row may be waiting for the lock above; they give the rest themselves
    c.execute(text("""
        WITH open_jobs AS (
            SELECT id, blocks_room, created_at FROM repairs
            WHERE hotel_id = :h AND staff_id IS NULL AND fixed_at IS NULL FOR UPDATE SKIP LOCKED
        ), waiting AS (
            SELECT id, row_number() OVER (ORDER BY blocks_room DESC, created_at, id) AS n FROM open_jobs
        ), free AS (
            SELECT s.id AS staff_id, row_number() OVER (ORDER BY
                (SELECT max(p.fixed_at) FROM repairs p WHERE p.staff_id = s.id) NULLS FIRST, s.display_name, s.id) AS n
            FROM staff s
            WHERE s.hotel_id = :h AND s.staff_kind = 'maintenance' AND s.is_active AND s.user_id IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM repairs p WHERE p.staff_id = s.id AND p.fixed_at IS NULL)
        )
        UPDATE repairs r SET staff_id = f.staff_id, assigned_at = now(), updated_at = now(), updated_by = 'auto'
        FROM waiting w JOIN free f USING (n) WHERE r.id = w.id"""), {"h": hotel_id})


def request_repair(c, hotel_id, room_id, item, blocks_room, by, redo_staff_id=None, details=None, guest_now=False) -> bool:
    """A new repair and its event, for a room the caller has locked (FOR UPDATE), given to a free person if there is one.
    Also used by the guest QR page.
    details: what the guest wrote. guest_now: that guest is in the room now. redo_staff_id: the job was not fixed and goes back to this person.
    False if the same repair is still open. A guest hears that only about their own report, never about one of the staff or an earlier guest."""
    same = f"{GUEST_OPEN} AND lower(p.details) = lower(:d)" if guest_now else "p.item = :i AND p.blocks_room = :b AND p.fixed_at IS NULL"
    if c.execute(text(f"SELECT 1 FROM repairs p WHERE p.hotel_id = :h AND p.room_id = :r AND {same} LIMIT 1"),
                 {"h": hotel_id, "r": room_id} | ({"d": details} if guest_now else {"i": item, "b": blocks_room})).first():  # fmt: skip
        return False
    new = c.execute(text("INSERT INTO repairs (hotel_id, room_id, item, blocks_room, details, guest_now, redo, staff_id, assigned_at, created_by, updated_by) "
                         "VALUES (:h, :r, :i, :b, :d, :g, CAST(:s AS uuid) IS NOT NULL, :s, CASE WHEN CAST(:s AS uuid) IS NOT NULL THEN now() END, "
                         ":by, :by) ON CONFLICT DO NOTHING RETURNING id"),
                    {"h": hotel_id, "r": room_id, "i": item, "b": blocks_room, "d": details, "g": guest_now, "s": redo_staff_id, "by": by}).scalar()  # fmt: skip
    if new is None:
        return False
    give_waiting(c, hotel_id)
    return add_event(c, hotel_id, "repair_requested", f"repair:{new}",
                     {"room_id": room_id, "item": item, "blocks_room": blocks_room}, by=by)


def room_fixed(c, me: Me, room_id, repair_id) -> None:
    """Event repair_done, once no blocking repair of the room is open. Until then the room must stay closed, and agent #4
    counts one repair_done for the whole room."""
    if not c.execute(text("SELECT 1 FROM repairs WHERE room_id = :r AND fixed_at IS NULL AND blocks_room LIMIT 1"), {"r": room_id}).first():
        add_event(c, me.hotel_id, "repair_done", f"repair_done:{repair_id}", {"room_id": room_id}, by=str(me.user_id))


@router.post("/rooms/{room_id}/repair-done", status_code=204)
def repair_done(room_id: uuid.UUID, me: Me = Depends(require("manager"))) -> None:
    """The manager closes every open repair of the room: nothing left to check."""
    with hotel_tx(me.hotel_id) as c:
        if c.execute(text("SELECT 1 FROM rooms WHERE id = :r FOR UPDATE"), {"r": room_id}).first() is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        ids = c.execute(text("UPDATE repairs SET fixed_at = now(), checked_at = now(), outcome = 'closed', updated_at = now(), "
                             "updated_by = :by WHERE room_id = :r AND fixed_at IS NULL RETURNING id"),
                        {"r": room_id, "by": str(me.user_id)}).scalars().all()  # fmt: skip
        if not ids:
            raise fail(409, "WRONG_STATE", "This room has no open repair.")
        room_fixed(c, me, room_id, max(ids))
        give_waiting(c, me.hotel_id)


@router.get("/repairs")
def open_repairs(me: Me = Depends(require("manager", "supervisor", "maintenance"))) -> list[dict]:
    """Repairs that are not fixed yet, oldest first."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(x) for x in c.execute(text(
            f"SELECT {JOB}, p.staff_id, s.display_name AS assigned_to "
            f"{FROM} LEFT JOIN staff s ON s.hotel_id = p.hotel_id AND s.id = p.staff_id "
            "WHERE p.fixed_at IS NULL ORDER BY p.created_at, p.id")).mappings()]  # fmt: skip


@router.get("/repairs/people")
def people(me: Me = Depends(require("manager"))) -> list[dict]:
    """The maintenance people a repair can be given to, with how many open jobs each one has."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(x) for x in c.execute(text(
            "SELECT s.id, s.display_name AS name, (SELECT count(*) FROM repairs p WHERE p.staff_id = s.id AND p.fixed_at IS NULL) AS jobs "
            "FROM staff s WHERE s.staff_kind = 'maintenance' AND s.is_active AND s.user_id IS NOT NULL ORDER BY 2, 1")).mappings()]  # fmt: skip


@router.get("/repairs/mine")
def mine(me: Me = Depends(require("maintenance"))) -> list[dict]:
    """My jobs that are not fixed yet: rooms closed to guests first, then the oldest."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(x) for x in c.execute(text(f"SELECT {JOB}, EXISTS (SELECT 1 FROM {PHOTOS}) AS has_photo {FROM} "
                                                f"WHERE p.staff_id = {MY_STAFF} AND p.fixed_at IS NULL "
                                                "ORDER BY p.blocks_room DESC, p.created_at, p.id"), {"u": me.user_id}).mappings()]  # fmt: skip


@router.get("/repairs/fixed")
def to_check(me: Me = Depends(require(*INSPECTORS))) -> list[dict]:
    """Fixed, and not checked yet, oldest first. minutes = from Start to Fixed. ai = what agent #6 says about the photo
    (null while it is running)."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(x) for x in c.execute(text(
            f"SELECT {JOB}, p.fixed_at, coalesce(s.display_name, u.display_name, '?') AS fixed_by, "
            "round(extract(epoch FROM p.fixed_at - p.started_at) / 60)::int AS minutes, "
            "e.payload->>'photo_id' AS photo_id, (SELECT a.output FROM agent_runs a WHERE a.hotel_id = p.hotel_id "
            "AND a.agent_name = 'agent:#6' AND a.input_event_id = e.id) AS ai "
            f"{FROM} LEFT JOIN staff s ON s.hotel_id = p.hotel_id AND s.id = p.staff_id "
            "LEFT JOIN events_outbox e ON e.hotel_id = p.hotel_id AND e.idempotency_key = 'repair_fixed:' || p.id "
            "LEFT JOIN users u ON u.hotel_id = p.hotel_id AND u.id::text = p.updated_by "
            "WHERE p.fixed_at IS NOT NULL AND p.checked_at IS NULL ORDER BY p.fixed_at, p.id")).mappings()]  # fmt: skip


def lock(c, repair_id, where="true", **p):
    """Locks the room of a repair (always the room first, so two presses wait for each other), then reads the repair."""
    c.execute(text("SELECT 1 FROM rooms WHERE id = (SELECT room_id FROM repairs WHERE id = :p) FOR UPDATE"), {"p": repair_id})
    r = c.execute(text(f"SELECT * FROM repairs WHERE id = :p AND {where}"), {"p": repair_id, **p}).first()
    if r is None:
        raise fail(404, "NOT_FOUND", "Repair not found.")
    return r


def save(c, me: Me, repair_id, what: str, **p) -> None:
    c.execute(text(f"UPDATE repairs SET {what}, updated_at = now(), updated_by = :by WHERE id = :p"),
              {"p": repair_id, "by": str(me.user_id), **p})  # fmt: skip


@router.post("/repairs/{repair_id}/assign", status_code=204)
def assign(repair_id: uuid.UUID, body: AssignIn, me: Me = Depends(require("manager"))) -> None:
    """The manager picks the person instead: gives the job to them, or to another one while it is not fixed (the clock starts again)."""
    with hotel_tx(me.hotel_id) as c:
        r = lock(c, repair_id)
        if r.fixed_at:
            raise fail(409, "WRONG_STATE", "This repair is already fixed.")
        if not c.execute(text("SELECT 1 FROM staff WHERE id = :s AND staff_kind = 'maintenance' AND is_active AND user_id IS NOT NULL"),
                         {"s": body.staff_id}).first():  # fmt: skip
            raise fail(404, "NOT_FOUND", "Maintenance person not found.")
        if r.staff_id != body.staff_id:
            save(c, me, r.id, "staff_id = :s, assigned_at = now(), started_at = NULL", s=body.staff_id)
            give_waiting(c, me.hotel_id)  # the person who had it may be free now


@router.post("/repairs/{repair_id}/start", status_code=204)
def start(repair_id: uuid.UUID, me: Me = Depends(require("maintenance"))) -> None:
    with hotel_tx(me.hotel_id) as c:
        r = lock(c, repair_id, f"staff_id = {MY_STAFF}", u=me.user_id)
        if r.started_at or r.fixed_at:
            raise fail(409, "WRONG_STATE", "This repair is already started.")
        save(c, me, r.id, "started_at = now()")


def fixing(c, me: Me, repair_id):
    """My own job (locked) while I am fixing it, else 404 / 409."""
    r = lock(c, repair_id, f"staff_id = {MY_STAFF}", u=me.user_id)
    if r.fixed_at or not r.started_at:
        raise fail(409, "WRONG_STATE", "Press Start first.")
    return r


@router.put("/repairs/{repair_id}/photos/fixed", status_code=201)
def upload(repair_id: uuid.UUID, raw: bytes = Body(media_type="image/jpeg"),
           me: Me = Depends(require("maintenance"))) -> dict:  # fmt: skip
    """The photo of my finished repair (raw JPEG body). A new photo replaces the last one for the check."""
    if len(raw) > MAX_PHOTO:  # the guard checks Content-Length; this also catches a body sent without one
        raise fail(413, "TOO_BIG", "The photo is too big.")
    with hotel_tx(me.hotel_id) as c:
        fixing(c, me, repair_id)  # someone else's job: 404 before any decoding
    with DECODE:
        jpeg = clean(raw)  # outside the lock: decoding takes a moment
    with hotel_tx(me.hotel_id) as c:
        r = fixing(c, me, repair_id)  # again: the job may have changed while decoding
        if c.execute(text("SELECT count(*) FROM photos WHERE repair_id = :p"), {"p": r.id}).scalar_one() >= MAX_PHOTOS:
            raise fail(409, "TOO_MANY_PHOTOS", "Too many photos for this room. Ask your supervisor.")
        pid = c.execute(text("INSERT INTO photos (hotel_id, repair_id, slot, sha256, created_by, updated_by) "
                             "VALUES (:h, :p, 'repair', :sha, :by, :by) RETURNING id"),
                        {"h": me.hotel_id, "p": r.id, "sha": hashlib.sha256(jpeg).hexdigest(), "by": str(me.user_id)}).scalar_one()  # fmt: skip
        path = photo_path(pid)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(jpeg)  # a failed write rolls the row back; a failed commit leaves an unused file (harmless)
        os.replace(tmp, path)
    return {"id": str(pid)}


@router.post("/repairs/{repair_id}/fixed", status_code=204)
def fixed(repair_id: uuid.UUID, me: Me = Depends(require("maintenance"))) -> None:
    """My job is fixed, with a photo of it. Agent #6 looks at the photo; the supervisor or the manager checks the work."""
    with hotel_tx(me.hotel_id) as c:
        r = fixing(c, me, repair_id)
        photo = c.execute(text(f"SELECT f.id FROM repairs p, {PHOTOS} AND p.id = :p ORDER BY f.created_at DESC, f.id DESC LIMIT 1"),
                          {"p": r.id}).scalar()  # fmt: skip
        if photo is None:
            raise fail(409, "PHOTOS_MISSING", "Take a photo of the finished repair first.")
        save(c, me, r.id, "fixed_at = now()")
        by = str(me.user_id)
        add_event(c, me.hotel_id, "repair_fixed", f"repair_fixed:{r.id}",
                  {"room_id": r.room_id, "repair_id": str(r.id), "photo_id": str(photo)}, by=by)  # fmt: skip
        add_job(c, me.hotel_id, "repair.check", {"repair_id": str(r.id)}, by=by)
        room_fixed(c, me, r.room_id, r.id)
        give_waiting(c, me.hotel_id)


@router.post("/repairs/{repair_id}/check", status_code=204)
def check(repair_id: uuid.UUID, body: CheckIn, me: Me = Depends(require(*INSPECTORS))) -> None:
    """Good work, or not fixed. Not fixed: this row stays as history and the same person gets a new job for it.
    If someone already reported the same problem again, that open report is used."""
    with hotel_tx(me.hotel_id) as c:
        r = lock(c, repair_id)
        if not r.fixed_at or r.checked_at:
            raise fail(409, "WRONG_STATE", "This repair is not waiting for a check.")
        save(c, me, r.id, "checked_at = now(), outcome = :o", o="good" if body.good else "not_fixed")
        if not body.good:
            request_repair(c, me.hotel_id, r.room_id, r.item, r.blocks_room, str(me.user_id), redo_staff_id=r.staff_id, details=r.details,
                           guest_now=r.guest_now)  # fmt: skip
