"""P3-T23 / P3-T24 (simple POC, D-033): the admin's setup screen. Admin only, this hotel only. Code only, no AI.

Hotel details, users (add, change role, on/off), rooms (add, edit), readiness rules R2/R3, checklist (view).
Every change writes an audit_log row (safety rule 4). Never log or audit a password or a PIN.
A new user's first password or PIN is shown once in the answer; only its Argon2id hash is saved.
PIN reset uses POST /auth/pin-reset (admin may call it).
"""

import json
import secrets
import uuid
from typing import Annotated, Literal
from zoneinfo import available_timezones

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from api.auth import PHONE_ROLES, WEB_ROLES, Me, audit, fail, ph, require
from api.tasks import CHECKLIST
from api.website import Prices, prices_of
from db import hotel_tx
from db.events import add_event
from db.seed import CREDITS, PEOPLE, SHIFT_DAYS

router = APIRouter(prefix="/api/v1/admin")
ADMIN = Depends(require("admin"))
ZONES = available_timezones()
Text = lambda n: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=n, pattern=r"^[^\x00-\x1f\x7f]*$")]  # noqa: E731
Days = Annotated[int, Field(ge=1, le=3650)]


class HotelIn(BaseModel):
    name: Text(100)
    time_zone: str = Field(max_length=64)
    photo_keep_days: Days
    lost_item_hold_days: Days | None = None
    pms_writeback_as: Literal["clean", "inspected"]


class NewUser(BaseModel):
    display_name: Text(80)
    role: Literal[WEB_ROLES + PHONE_ROLES]
    email: str | None = Field(None, max_length=254, pattern=r"^[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+$")  # web roles only


class UserChange(BaseModel):
    role: Literal[WEB_ROLES + PHONE_ROLES] | None = None
    is_active: bool | None = None


class RoomIn(BaseModel):
    number: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[1-9][0-9]{0,2}$")]  # 1 to 999
    floor: int = Field(ge=0, le=25)
    room_type: Literal["standard", "regular", "deluxe"] = "standard"  # same names as api/website.py


class RulesIn(BaseModel):
    R2: bool  # photo proof
    R3: bool  # supervisor inspection


def note(c, me: Me, action, table, row_id, after, before=None):
    audit(c, me.hotel_id, action, row_id, after, "user", str(me.user_id), table=table, before=before)


# ---- Hotel -------------------------------------------------------------------------------------------------
HOTEL = "SELECT name, time_zone, photo_keep_days, lost_item_hold_days, pms_writeback_as FROM hotels WHERE id = :h"


@router.get("/hotel")
def get_hotel(me: Me = ADMIN) -> dict:
    with hotel_tx(me.hotel_id) as c:
        return dict(c.execute(text(HOTEL), {"h": me.hotel_id}).mappings().one())


@router.post("/hotel")
def set_hotel(body: HotelIn, me: Me = ADMIN) -> dict:
    if body.time_zone not in ZONES:
        raise fail(400, "BAD_TIME_ZONE", "Pick a time zone from the list.")
    with hotel_tx(me.hotel_id) as c:
        before = dict(c.execute(text(HOTEL + " FOR UPDATE"), {"h": me.hotel_id}).mappings().one())
        after = body.model_dump()
        c.execute(text("UPDATE hotels SET name = :name, time_zone = :time_zone, photo_keep_days = :photo_keep_days, "
                       "lost_item_hold_days = :lost_item_hold_days, pms_writeback_as = :pms_writeback_as, "
                       "updated_at = now(), updated_by = :by WHERE id = :h"),
                  after | {"h": me.hotel_id, "by": str(me.user_id)})  # fmt: skip
        note(c, me, "hotel_changed", "hotels", me.hotel_id, after, before)
        return after


@router.get("/website")
def get_website(me: Me = ADMIN) -> dict:
    """Prices, extras and the cancel rule of the hotel website. sample = the admin has not saved any yet."""
    with hotel_tx(me.hotel_id) as c:
        p, sample = prices_of(c, me.hotel_id)
        return p.model_dump() | {"sample": sample}


@router.post("/website")
def set_website(body: Prices, me: Me = ADMIN) -> dict:
    """For new bookings only: a booking keeps the price and the cancel day it was made with."""
    with hotel_tx(me.hotel_id) as c:
        c.execute(text("SELECT 1 FROM hotels WHERE id = :h FOR UPDATE"), {"h": me.hotel_id})
        before, sample = prices_of(c, me.hotel_id)
        after = body.model_dump()
        c.execute(text("UPDATE hotels SET settings = settings || jsonb_build_object('website', CAST(:s AS jsonb)), "
                       "updated_at = now(), updated_by = :by WHERE id = :h"),
                  {"s": json.dumps(after), "h": me.hotel_id, "by": str(me.user_id)})  # fmt: skip
        note(c, me, "website_prices_changed", "hotels", me.hotel_id, after, None if sample else before.model_dump())
        return after | {"sample": False}


# ---- Users -------------------------------------------------------------------------------------------------
@router.get("/users")
def users(me: Me = ADMIN) -> list[dict]:
    """No hashes, ever. has_pin only says if a phone user can log in."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            "SELECT u.id, u.display_name, r.name AS role, u.email, u.is_active, u.pin_hash IS NOT NULL AS has_pin, "
            "u.locked_until > now() AS locked FROM users u JOIN roles r ON r.id = u.role_id "
            "WHERE u.hotel_id = :h ORDER BY r.name, u.display_name"), {"h": me.hotel_id}).mappings()]  # fmt: skip


def set_staff(c, me: Me, user_id, name, role, active):
    """Keeps the user's worker (staff) row in step with the role, like the seed: admin has none, a cleaner
    gets a room limit and an all-day shift for the next SHIFT_DAYS days so agent #1 can give them rooms."""
    kind = PEOPLE[role][0]
    p = {"h": me.hotel_id, "u": user_id, "k": kind, "n": name, "on": active and kind is not None,
         "cr": CREDITS if kind == "cleaner" else None, "by": str(me.user_id)}  # fmt: skip
    staff_id = c.execute(text("UPDATE staff SET staff_kind = coalesce(:k, staff_kind), is_active = :on, "
                              "max_credits_per_shift = :cr, updated_at = now(), updated_by = :by "
                              "WHERE hotel_id = :h AND user_id = :u RETURNING id"), p).scalar()  # fmt: skip
    if staff_id is None and kind:
        staff_id = c.execute(text("INSERT INTO staff (hotel_id, user_id, display_name, staff_kind, max_credits_per_shift, "
                                  "is_active, created_by, updated_by) VALUES (:h, :u, :n, :k, :cr, :on, :by, :by) RETURNING id"),
                             p).scalar()  # fmt: skip
    if kind == "cleaner":  # only the days that have no shift yet, in the hotel's own time zone
        c.execute(text(
            "INSERT INTO shifts (hotel_id, staff_id, shift_date, starts_at, ends_at, created_by, updated_by) "
            "SELECT :h, :s, d, d::timestamp AT TIME ZONE z, (d + 1)::timestamp AT TIME ZONE z - interval '1 microsecond', :by, :by "
            "FROM (SELECT time_zone AS z, (now() AT TIME ZONE time_zone)::date AS today FROM hotels WHERE id = :h) x, "
            "LATERAL (SELECT (today + i) AS d FROM generate_series(0, :days - 1) i) g "
            "WHERE NOT EXISTS (SELECT 1 FROM shifts WHERE hotel_id = :h AND staff_id = :s AND shift_date = d)"),
            p | {"s": staff_id, "days": SHIFT_DAYS})  # fmt: skip


@router.post("/users", status_code=201)
def add_user(body: NewUser, me: Me = ADMIN) -> dict:
    web = body.role in WEB_ROLES
    if web != bool(body.email):
        raise fail(400, "BAD_INPUT", "Web roles need an email; phone roles must not have one.")
    secret = secrets.token_urlsafe(12) if web else f"{secrets.randbelow(10**6):06d}"
    try:
        with hotel_tx(me.hotel_id) as c:
            user_id = c.execute(text(
                "INSERT INTO users (hotel_id, role_id, display_name, email, password_hash, pin_hash, created_by, updated_by) "
                "SELECT :h, r.id, :n, :e, :pw, :pin, :by, :by FROM roles r WHERE r.hotel_id = :h AND r.name = :role RETURNING id"),
                {"h": me.hotel_id, "n": body.display_name, "e": body.email, "role": body.role, "by": str(me.user_id),
                 "pw": ph.hash(secret) if web else None, "pin": None if web else ph.hash(secret)}).scalar_one()  # fmt: skip
            set_staff(c, me, user_id, body.display_name, body.role, True)
            note(c, me, "user_added", "users", user_id, {"role": body.role, "login": "password" if web else "pin"})
    except IntegrityError:
        raise fail(409, "EMAIL_TAKEN", "Someone already uses this email.") from None
    # Shown once to the admin; never logged, never saved in plain text.
    return {"user_id": str(user_id), "login": body.email if web else "pin", "secret": secret}


@router.post("/users/{user_id}")
def change_user(user_id: uuid.UUID, body: UserChange, me: Me = ADMIN) -> dict:
    if user_id == me.user_id:
        raise fail(409, "NOT_YOURSELF", "You cannot change your own account.")
    with hotel_tx(me.hotel_id) as c:
        # Agent #1's lock: nobody gives this person a room while we list the rooms they must hand back.
        c.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"agent:#1:{me.hotel_id}"})
        u = c.execute(text("SELECT u.display_name, r.name AS role, u.is_active FROM users u JOIN roles r ON r.id = u.role_id "
                           "WHERE u.hotel_id = :h AND u.id = :u FOR UPDATE OF u"), {"h": me.hotel_id, "u": user_id}).first()  # fmt: skip
        if u is None:
            raise fail(404, "NOT_FOUND", "User not found.")
        role = body.role or u.role
        active = u.is_active if body.is_active is None else body.is_active
        if (role in WEB_ROLES) != (u.role in WEB_ROLES):  # a web user logs in with a password, a phone user with a PIN
            raise fail(409, "ROLE_GROUP", "Web and phone roles log in differently. Add a new user instead.")
        # Turning someone off ends their logins, so turning them on again later does not bring old cookies back.
        c.execute(text("UPDATE users u SET role_id = r.id, is_active = :on, updated_at = now(), updated_by = :by, "
                       "session_version = session_version + CASE WHEN :on THEN 0 ELSE 1 END "
                       "FROM roles r WHERE r.hotel_id = :h AND r.name = :role AND u.hotel_id = :h AND u.id = :u"),
                  {"h": me.hotel_id, "u": user_id, "role": role, "on": active, "by": str(me.user_id)})  # fmt: skip
        set_staff(c, me, user_id, u.display_name, role, active)
        # Turned off, or moved from cleaner to another job: agent #1 gives their unfinished rooms to another cleaner (agents own tasks).
        if u.is_active and (not active or (u.role == "staff" and role != "staff")):
            for t in c.execute(text("SELECT t.id, t.room_id, t.updated_at FROM tasks t JOIN staff s ON s.hotel_id = t.hotel_id "
                                    "AND s.id = t.staff_id WHERE t.hotel_id = :h AND s.user_id = :u "
                                    "AND t.status IN ('assigned', 'cleaning')"), {"h": me.hotel_id, "u": user_id}):  # fmt: skip
                add_event(c, me.hotel_id, "cleaner_turned_off", f"off:{t.id}:{t.updated_at.isoformat()}",
                          {"room_id": t.room_id, "task_id": str(t.id)}, by=str(me.user_id))
        after = {"role": role, "is_active": active}
        note(c, me, "user_changed", "users", user_id, after, {"role": u.role, "is_active": u.is_active})
        return after


# ---- Rooms -------------------------------------------------------------------------------------------------
@router.get("/rooms")
def rooms(me: Me = ADMIN) -> list[dict]:
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            "SELECT id, number, floor, room_type, occupancy, condition FROM rooms WHERE hotel_id = :h "
            "ORDER BY floor, length(number), number"), {"h": me.hotel_id}).mappings()]  # fmt: skip


@router.post("/rooms", status_code=201)
def add_room(body: RoomIn, me: Me = ADMIN) -> dict:
    """A new room starts Vacant and Dirty (database defaults): it is cleaned and checked before it is Ready."""
    try:
        with hotel_tx(me.hotel_id) as c:
            room_id = c.execute(text("INSERT INTO rooms (hotel_id, number, floor, room_type, created_by, updated_by) "
                                     "VALUES (:h, :number, :floor, :room_type, :by, :by) RETURNING id"),
                                body.model_dump() | {"h": me.hotel_id, "by": str(me.user_id)}).scalar_one()  # fmt: skip
            note(c, me, "room_added", "rooms", room_id, body.model_dump())
    except IntegrityError:
        raise fail(409, "ROOM_NUMBER_TAKEN", "This hotel already has a room with this number.") from None
    return {"id": str(room_id)} | body.model_dump()


@router.post("/rooms/{room_id}")
def edit_room(room_id: uuid.UUID, body: RoomIn, me: Me = ADMIN) -> dict:
    """Number, floor and type only. The room's state is never set here (only events and agent #4 do that)."""
    try:
        with hotel_tx(me.hotel_id) as c:
            before = c.execute(text("SELECT number, floor, room_type FROM rooms WHERE hotel_id = :h AND id = :r FOR UPDATE"),
                               {"h": me.hotel_id, "r": room_id}).mappings().first()  # fmt: skip
            if before is None:
                raise fail(404, "NOT_FOUND", "Room not found.")
            c.execute(text("UPDATE rooms SET number = :number, floor = :floor, room_type = :room_type, version = version + 1, "
                           "updated_at = now(), updated_by = :by WHERE hotel_id = :h AND id = :r"),
                      body.model_dump() | {"h": me.hotel_id, "r": room_id, "by": str(me.user_id)})  # fmt: skip
            note(c, me, "room_changed", "rooms", room_id, body.model_dump(), dict(before))
    except IntegrityError:
        raise fail(409, "ROOM_NUMBER_TAKEN", "This hotel already has a room with this number.") from None
    return {"id": str(room_id)} | body.model_dump()


@router.get("/guest-qr")
def guest_qr(me: Me = Depends(require("admin", "manager"))) -> list[dict]:
    """Each room's QR token, to print the stickers (api/guest.py). Plain text so it can be printed again."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            "SELECT id AS room_id, number, guest_token AS token, occupancy IN ('occupied', 'due_out') AS accepting FROM rooms WHERE hotel_id = :h "
            "ORDER BY floor, length(number), number"), {"h": me.hotel_id}).mappings()]  # fmt: skip


@router.post("/rooms/{room_id}/guest-token")
def new_guest_token(room_id: uuid.UUID, me: Me = ADMIN) -> dict:
    """A new QR code for one room: the old sticker stops working at once. The token is never written to the audit log."""
    with hotel_tx(me.hotel_id) as c:
        token = c.execute(text("UPDATE rooms SET guest_token = replace(gen_random_uuid()::text, '-', ''), version = version + 1, "
                               "updated_at = now(), updated_by = :by WHERE hotel_id = :h AND id = :r RETURNING guest_token"),
                          {"h": me.hotel_id, "r": room_id, "by": str(me.user_id)}).scalar()  # fmt: skip
        if token is None:
            raise fail(404, "NOT_FOUND", "Room not found.")
        note(c, me, "guest_qr_reset", "rooms", room_id, {})
    return {"room_id": str(room_id), "token": token}


# ---- Readiness rules and checklist -------------------------------------------------------------------------
LATEST = "SELECT version, rules FROM readiness_rule_sets WHERE hotel_id = :h ORDER BY version DESC LIMIT 1"


@router.get("/rules")
def rules(me: Me = ADMIN) -> dict:
    with hotel_tx(me.hotel_id) as c:
        row = c.execute(text(LATEST), {"h": me.hotel_id}).mappings().first()
        return dict(row) if row else {"version": 0, "rules": None}


@router.post("/rules")
def set_rules(body: RulesIn, me: Me = ADMIN) -> dict:
    """Add-only: a new version row; agent #4 reads the newest. R1, R4, R5, R6 always stay on (database check)."""
    new = dict.fromkeys(("R1", "R4", "R5", "R6"), True) | body.model_dump()
    try:
        with hotel_tx(me.hotel_id) as c:
            old = c.execute(text(LATEST), {"h": me.hotel_id}).mappings().first()
            version = (old["version"] if old else 0) + 1
            row_id = c.execute(text("INSERT INTO readiness_rule_sets (hotel_id, version, rules, created_by, updated_by) "
                                    "VALUES (:h, :v, CAST(:rules AS jsonb), :by, :by) RETURNING id"),
                               {"h": me.hotel_id, "v": version, "rules": json.dumps(new), "by": str(me.user_id)}).scalar_one()  # fmt: skip
            note(c, me, "rules_changed", "readiness_rule_sets", row_id, {"version": version} | new,
                 old and {"version": old["version"]} | old["rules"])
    except IntegrityError:  # someone else saved a version at the same moment
        raise fail(409, "TRY_AGAIN", "Someone changed the rules just now. Please try again.") from None
    return {"version": version, "rules": new}


@router.get("/checklist")
def checklist(me: Me = ADMIN) -> list[dict]:
    """View only in the POC: the fixed list every cleaner ticks (P3-T02)."""
    return [{"id": i, "must": m} for i, m in CHECKLIST]
