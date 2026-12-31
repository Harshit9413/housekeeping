"""P3-T23 / P3-T24 (simple POC, D-033): the admin's setup screen. Admin only, this hotel only. Code only, no AI.

Hotel details, users (add, change role, on/off, delete), rooms (add, edit, on/off, delete an unused one), readiness rules R2/R3, checklist (view).
Every change writes an audit_log row (safety rule 4). Never log or audit a password or a PIN.
A new user's first password or PIN is shown once in the answer; only its Argon2id hash is saved.
PIN reset uses POST /auth/pin-reset (admin may call it).
"""

import json
import secrets
import uuid
from typing import Annotated, Literal
from datetime import datetime
from pathlib import Path
from zoneinfo import TZPATH, ZoneInfo, available_timezones

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from api.auth import DECLINED, EMAIL, PHONE_ROLES, WAITING, WEB_ROLES, Me, audit, fail, ph, require
from api.tasks import CHECKLIST
from api.website import EXTRAS, HotelContact, Prices, contact_of, prices_of
from db import hotel_tx
from db.events import add_event
from db.rooms import ARRIVAL, GUEST_IN, OCCUPANCY, STATUS, STAY_DONE, TO_INSPECT
from db.seed import CREDITS, PEOPLE, SHIFT_DAYS
from worker.agents.a01_assignment import TODAY

router = APIRouter(prefix="/api/v1/admin")
ADMIN = Depends(require("admin"))
ZONES = available_timezones() - {"Factory", "localtime"}  # these two are no place
LOST_DAYS, VALUABLE_DAYS = 30, 90  # the hotel policy for lost items: used when the admin sets no days; a valuable item never gets less
Text = lambda n: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=n, pattern=r"^[^\x00-\x1f\x7f]*$")]  # noqa: E731
DELETED = "(u.email IS NULL AND u.pin_hash IS NULL)"  # no way left to log in: see delete_user
# Has done something in the hotel, or has a room, a request or a repair now. Such a user can be turned off, not deleted (owner's rule, every role).
# Their own password does not count. ponytail: reads the whole tables; an index on created_by if the Users page gets slow.
BY = ("events_outbox", "photos", "minibar_uses", "guest_requests", "repairs", "lost_items", "loss_reports", "linens", "laundry_movements", "website_requests")
HAS_WORK = ("coalesce(u.id::text IN (" + " UNION ".join(f"SELECT created_by FROM {t} UNION SELECT updated_by FROM {t}" for t in BY)
            + " UNION SELECT actor_id FROM audit_log WHERE actor_type = 'user' AND action <> 'password_changed') "
            "OR u.id IN (SELECT s.user_id FROM staff s WHERE s.id IN (SELECT staff_id FROM tasks UNION SELECT staff_id FROM guest_requests "
            "UNION SELECT staff_id FROM repairs)), false)")
Days = Annotated[int, Field(ge=1, le=3650, strict=True)]


class HotelIn(HotelContact):
    name: Text(100)
    time_zone: str = Field(max_length=64)
    photo_keep_days: Days
    lost_item_hold_days: Days | None = None
    pms_writeback_as: Literal["clean", "inspected"]


class NewUser(BaseModel):
    display_name: Text(80)
    role: Literal[WEB_ROLES + PHONE_ROLES]
    email: str | None = Field(None, max_length=254, pattern=EMAIL)  # web roles only


class UserChange(BaseModel):
    display_name: Text(80) | None = None
    role: Literal[WEB_ROLES + PHONE_ROLES] | None = None
    is_active: bool | None = None


class RoomIn(BaseModel):
    number: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[1-9][0-9]{0,3}$")]  # 1 to 9999
    floor: int = Field(ge=0, le=99, strict=True)  # the screen warns when it does not fit the number (room 154 = floor 1)
    room_type: Literal["standard", "regular", "deluxe"]  # same names as api/website.py


class RulesIn(BaseModel):
    R2: bool | None = None  # photo proof. Left out = stays as it is, so an old page cannot change the other rule back
    R3: bool | None = None  # supervisor inspection


def note(c, me: Me, action, table, row_id, after, before=None):
    audit(c, me.hotel_id, action, row_id, after, "user", str(me.user_id), table=table, before=before)


# ---- Hotel -------------------------------------------------------------------------------------------------
def zone_list() -> list[tuple[str, str]]:
    """(time zone, country code) of every place in the system's own time zone table, then UTC."""
    for folder in TZPATH:
        if (table := Path(folder, "zone.tab")).exists():
            rows = [line.split("\t") for line in table.read_text().splitlines() if line and line[0] != "#"]
            return sorted((r[2], r[0]) for r in rows if r[2] in ZONES) + [("UTC", "")]
    return [(z, "") for z in sorted(ZONES)]  # no table: the names alone still work


@router.get("/zones")
def zones(me: Me = ADMIN) -> list[dict]:
    """For the search box: time zone, country code and what the clock there differs from UTC now, like +05:30."""
    now = datetime.now().astimezone()
    return [{"zone": z, "country": c, "offset": f"{now.astimezone(ZoneInfo(z)):%:z}"} for z, c in zone_list()]


HOTEL = "SELECT name, time_zone, photo_keep_days, lost_item_hold_days, pms_writeback_as FROM hotels WHERE id = :h"


@router.get("/hotel")
def get_hotel(me: Me = ADMIN) -> dict:
    with hotel_tx(me.hotel_id) as c:
        # ponytail: pms_kind only says if a PMS is there; nothing is sent to one yet (pms_writeback_as is saved for that day)
        pms = c.execute(text("SELECT pms_kind IS NOT NULL FROM hotels WHERE id = :h"), {"h": me.hotel_id}).scalar_one()
        return dict(c.execute(text(HOTEL), {"h": me.hotel_id}).mappings().one()) | contact_of(c, me.hotel_id).model_dump() | {
            "pms_connected": pms, "lost_days": LOST_DAYS, "valuable_days": VALUABLE_DAYS}  # fmt: skip


@router.post("/hotel")
def set_hotel(body: HotelIn, me: Me = ADMIN) -> dict:
    if body.time_zone not in ZONES:
        raise fail(400, "BAD_TIME_ZONE", "Pick a time zone from the list.")
    with hotel_tx(me.hotel_id) as c:
        before = dict(c.execute(text(HOTEL + " FOR UPDATE"), {"h": me.hotel_id}).mappings().one()) | contact_of(c, me.hotel_id).model_dump()
        after = body.model_dump()
        c.execute(text("UPDATE hotels SET name = :name, time_zone = :time_zone, photo_keep_days = :photo_keep_days, "
                       "lost_item_hold_days = :lost_item_hold_days, pms_writeback_as = :pms_writeback_as, "
                       "settings = settings || jsonb_build_object('contact', CAST(:contact AS jsonb)), "
                       "updated_at = now(), updated_by = :by WHERE id = :h"),
                  after | {"h": me.hotel_id, "by": str(me.user_id), "contact": json.dumps({k: after[k] for k in HotelContact.model_fields})})  # fmt: skip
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
    """For new bookings only: a booking keeps the price and the cancel day it was made with.
    An extra that is turned off (no price) keeps its last price for the day it is on again."""
    with hotel_tx(me.hotel_id) as c:
        c.execute(text("SELECT 1 FROM hotels WHERE id = :h FOR UPDATE"), {"h": me.hotel_id})
        before, sample = prices_of(c, me.hotel_id)
        last = {f"last_{e}": getattr(body, e) or getattr(before, e) or getattr(before, f"last_{e}") for e in EXTRAS}
        after = body.model_dump() | last
        c.execute(text("UPDATE hotels SET settings = settings || jsonb_build_object('website', CAST(:s AS jsonb)), "
                       "updated_at = now(), updated_by = :by WHERE id = :h"),
                  {"s": json.dumps(after), "h": me.hotel_id, "by": str(me.user_id)})  # fmt: skip
        note(c, me, "website_prices_changed", "hotels", me.hotel_id, after, None if sample else before.model_dump())
        return after | {"sample": False}


# ---- Users -------------------------------------------------------------------------------------------------
@router.get("/users")
def users(me: Me = ADMIN) -> list[dict]:
    """No hashes, ever. has_pin only says if a phone user can log in. you = the admin who asks. has_work = cannot be deleted."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            f"SELECT u.id, u.display_name, CASE WHEN NOT {WAITING} AND NOT {DECLINED} THEN r.name END AS role, u.email, u.is_active, u.pin_hash IS NOT NULL AS has_pin, "
            f"u.locked_until > now() AS locked, {WAITING} AS waiting, u.id = :me AS you, {HAS_WORK} AS has_work, {DECLINED} AS declined, "
            f"CASE WHEN {DECLINED} THEN u.updated_at END AS declined_at, CASE WHEN {DECLINED} THEN by.display_name END AS declined_by "
            "FROM users u LEFT JOIN roles r ON r.id = u.role_id LEFT JOIN users by ON by.hotel_id = u.hotel_id AND by.id::text = u.updated_by "
            f"WHERE u.hotel_id = :h AND NOT {DELETED} ORDER BY r.name, u.display_name"), {"h": me.hotel_id, "me": me.user_id}).mappings()]  # fmt: skip


def set_staff(c, me: Me, user_id, name, role, active):
    """Keeps the user's worker (staff) row in step with the role, like the seed: admin has none, a cleaner
    gets a room limit and an all-day shift for the next SHIFT_DAYS days so agent #1 can give them rooms."""
    kind = PEOPLE[role][0]
    p = {"h": me.hotel_id, "u": user_id, "k": kind, "n": name, "on": active and kind is not None,
         "cr": CREDITS if kind == "cleaner" else None, "by": str(me.user_id)}  # fmt: skip
    staff_id = c.execute(text("UPDATE staff SET display_name = :n, staff_kind = coalesce(:k, staff_kind), is_active = :on, "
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


def lock_users(c, me: Me) -> None:
    """One change of a user at a time, and only by someone who is still an active admin: two admins who turn each other off at the
    same moment cannot both succeed. Nobody changes their own role or on/off, so one active admin always stays.
    It is agent #1's lock too: nobody gets a room while the rooms they must hand back are listed."""
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"agent:#1:{me.hotel_id}"})
    if not c.execute(text("SELECT 1 FROM users u JOIN roles r ON r.id = u.role_id WHERE u.hotel_id = :h AND u.id = :u AND u.is_active "
                          "AND r.name = 'admin'"), {"h": me.hotel_id, "u": me.user_id}).first():  # fmt: skip
        raise fail(401, "NOT_LOGGED_IN", "Please log in.")


def one_admin():
    """One admin per hotel. Only an active admin gets here and nobody changes their own account, so the hotel already has one."""
    return fail(409, "ONE_ADMIN", "This hotel already has an admin. Pick another role.")


@router.post("/users", status_code=201)
def add_user(body: NewUser, me: Me = ADMIN) -> dict:
    if body.role == "admin":
        raise one_admin()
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
    if user_id == me.user_id and (body.role is not None or body.is_active is not None):  # your own name is fine
        raise fail(409, "NOT_YOURSELF", "You cannot turn off your own account or change its role.")
    with hotel_tx(me.hotel_id) as c:
        lock_users(c, me)
        u = c.execute(text(f"SELECT u.display_name, r.name AS role, u.is_active, {WAITING} AS waiting, {DECLINED} AS declined FROM users u LEFT JOIN roles r ON r.id = u.role_id "
                           f"WHERE u.hotel_id = :h AND u.id = :u AND NOT {DELETED} FOR UPDATE OF u"), {"h": me.hotel_id, "u": user_id}).first()  # fmt: skip
        if u is None:
            raise fail(404, "NOT_FOUND", "User not found.")
        if u.declined:  # never approved, so nothing here turns it on
            raise fail(409, "DECLINED", "This sign-up was declined. Delete it, then the person can sign up again.")
        if u.waiting and body.is_active is False:  # decline: off as before, and still no role
            c.execute(text("UPDATE users SET updated_at = now(), updated_by = :by WHERE hotel_id = :h AND id = :u"),
                      {"h": me.hotel_id, "u": user_id, "by": str(me.user_id)})  # fmt: skip
            note(c, me, "user_declined", "users", user_id, {"is_active": False})
            return {"role": None, "is_active": False}
        if u.waiting and not (body.role and body.is_active):
            raise fail(400, "ROLE_NEEDED", "Select a role, then approve or decline.")
        name, role = body.display_name or u.display_name, body.role or u.role
        active = u.is_active if body.is_active is None else body.is_active
        if (role in WEB_ROLES) != (u.waiting or u.role in WEB_ROLES):  # a web user logs in with a password, a phone user with a PIN
            raise fail(409, "ROLE_GROUP", "Web and phone roles log in differently. Add a new user instead.")
        if u.role == "admin" and role != "admin":
            raise fail(409, "ADMIN_ROLE", "The admin's role cannot be changed.")
        if role == "admin" and (u.role != "admin" or (active and not u.is_active)):  # an extra admin from before can still be turned off
            raise one_admin()
        # Turning someone off ends their logins, so turning them on again later does not bring old cookies back.
        c.execute(text("UPDATE users u SET display_name = :n, role_id = r.id, is_active = :on, updated_at = now(), updated_by = :by, "
                       "session_version = session_version + CASE WHEN :on THEN 0 ELSE 1 END "
                       "FROM roles r WHERE r.hotel_id = :h AND r.name = :role AND u.hotel_id = :h AND u.id = :u"),
                  {"h": me.hotel_id, "u": user_id, "n": name, "role": role, "on": active, "by": str(me.user_id)})  # fmt: skip
        set_staff(c, me, user_id, name, role, active)
        # Turned off, or moved from cleaner to another job: agent #1 gives their unfinished rooms to another cleaner (agents own tasks).
        if u.is_active and (not active or (u.role == "staff" and role != "staff")):
            for t in c.execute(text("SELECT t.id, t.room_id, t.updated_at FROM tasks t JOIN staff s ON s.hotel_id = t.hotel_id "
                                    "AND s.id = t.staff_id WHERE t.hotel_id = :h AND s.user_id = :u "
                                    "AND t.status IN ('assigned', 'cleaning')"), {"h": me.hotel_id, "u": user_id}):  # fmt: skip
                add_event(c, me.hotel_id, "cleaner_turned_off", f"off:{t.id}:{t.updated_at.isoformat()}",
                          {"room_id": t.room_id, "task_id": str(t.id)}, by=str(me.user_id))
        after = {"role": role, "is_active": active}
        renamed = {"display_name": name} if name != u.display_name else {}
        note(c, me, "user_changed", "users", user_id, after | renamed, {"role": None if u.waiting else u.role, "is_active": u.is_active}
             | ({"display_name": u.display_name} if renamed else {}))  # fmt: skip
        return after | renamed


@router.post("/users/{user_id}/delete", status_code=204)
def delete_user(user_id: uuid.UUID, me: Me = ADMIN) -> None:
    """Only someone who never did anything here (HAS_WORK), the same for every role; never yourself, so never the last admin.
    Gone from every list and login, and the email is free again. The row stays: the audit log still says who was deleted."""
    if user_id == me.user_id:
        raise fail(409, "NOT_YOURSELF", "You cannot delete your own account.")
    with hotel_tx(me.hotel_id) as c:
        lock_users(c, me)
        u = c.execute(text(f"SELECT u.display_name, r.name AS role, {HAS_WORK} AS has_work FROM users u LEFT JOIN roles r ON r.id = u.role_id "
                           f"WHERE u.hotel_id = :h AND u.id = :u AND NOT {DELETED} FOR UPDATE OF u"), {"h": me.hotel_id, "u": user_id}).first()  # fmt: skip
        if u is None:
            raise fail(404, "NOT_FOUND", "User not found.")
        if u.has_work:
            raise fail(409, "HAS_WORK", "This user has work history. Turn them off instead.")
        c.execute(text("UPDATE users SET email = NULL, password_hash = NULL, pin_hash = NULL, is_active = false, "
                       "session_version = session_version + 1, updated_at = now(), updated_by = :by WHERE hotel_id = :h AND id = :u"),
                  {"h": me.hotel_id, "u": user_id, "by": str(me.user_id)})  # fmt: skip
        if u.role:  # a sign-up has none, and no worker row
            set_staff(c, me, user_id, u.display_name, u.role, False)
        note(c, me, "user_deleted", "users", user_id, {}, {"role": u.role})


@router.post("/users/{user_id}/password")
def new_password(user_id: uuid.UUID, me: Me = ADMIN) -> dict:
    """Forgotten password: a new one, shown once. Only for an active web user; ends their logins. PINs: /auth/pin-reset."""
    if user_id == me.user_id:
        raise fail(409, "NOT_YOURSELF", "Change your own password in Profile.")
    secret = secrets.token_urlsafe(12)
    with hotel_tx(me.hotel_id) as c:
        email = c.execute(text("UPDATE users u SET password_hash = :p, session_version = session_version + 1, updated_at = now(), "
                               "updated_by = :by FROM roles r WHERE r.id = u.role_id AND r.name = ANY(:roles) AND u.is_active "
                               "AND u.hotel_id = :h AND u.id = :u RETURNING u.email"),
                          {"p": ph.hash(secret), "by": str(me.user_id), "roles": list(WEB_ROLES), "h": me.hotel_id, "u": user_id}).scalar()  # fmt: skip
        if email is None:
            raise fail(404, "NOT_FOUND", "User not found.")
        note(c, me, "password_reset", "users", user_id, {})
    return {"login": email, "secret": secret}


# ---- Rooms -------------------------------------------------------------------------------------------------
# Why a room cannot be turned off now: the guest in it, website stays from today on, or a guest the front desk expects.
# checked_in_at: that guest is in the room (guest) or has left again; the minute is for the worker, which sets Occupied a moment later.
IN_USE = (f"{GUEST_IN} AS guest, (SELECT count(*) FROM website_requests w WHERE w.hotel_id = r.hotel_id AND r.id = ANY(w.room_ids) "
          f"AND w.cancelled_at IS NULL AND w.leave > {TODAY} AND (w.checked_in_at IS NULL OR w.checked_in_at > now() - interval '1 minute')) AS booked, "
          f"(r.occupancy = 'arrival_today' OR {ARRIVAL} IS NOT NULL) AS expected")


@router.get("/rooms")
def rooms(me: Me = ADMIN) -> list[dict]:
    """Every room, also turned off. task_status and to_inspect are for the same status words as the Room board (api/tasks.py).
    problem, since, waiting, more: why a room is closed. The oldest open repair that closes it, then one that is fixed but not checked yet
    (somebody closed the room by hand as well), then a repair that does not close a room by itself; more = others of the same kind."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            f"SELECT r.id, r.number, r.floor, r.room_type, r.turned_off, {OCCUPANCY} AS occupancy, {STATUS} AS condition, "
            f"CASE WHEN NOT {STAY_DONE} THEN t.status END AS task_status, coalesce({TO_INSPECT}, false) AS to_inspect, "
            f"{IN_USE}, room_has_history(r.id) AS history, p.item AS problem, p.since, coalesce(p.waiting, false) AS waiting, coalesce(p.n - 1, 0) AS more "
            "FROM rooms r JOIN hotels h ON h.id = r.hotel_id LEFT JOIN LATERAL (SELECT * FROM tasks t WHERE t.hotel_id = r.hotel_id AND t.room_id = r.id "
            "ORDER BY t.id DESC LIMIT 1) t ON true "
            "LEFT JOIN LATERAL (SELECT p.item, to_char(p.created_at AT TIME ZONE h.time_zone, 'FMDD Mon YYYY') AS since, p.fixed_at IS NOT NULL AS waiting, "
            "count(*) OVER (PARTITION BY p.blocks_room) AS n "
            "FROM repairs p WHERE p.hotel_id = r.hotel_id AND p.room_id = r.id AND p.checked_at IS NULL "
            "ORDER BY p.blocks_room DESC, p.fixed_at IS NOT NULL, p.created_at, p.id LIMIT 1) p ON true WHERE r.hotel_id = :h "
            "ORDER BY r.floor, length(r.number), r.number"), {"h": me.hotel_id}).mappings()]  # fmt: skip


@router.post("/rooms", status_code=201)
def add_room(body: RoomIn, me: Me = ADMIN) -> dict:
    """A new room starts Vacant and Dirty (database defaults): it is cleaned and checked before it is Ready.
    The event makes its cleaning task (agents #2 and #1), as for any other dirty room."""
    try:
        with hotel_tx(me.hotel_id) as c:
            room_id = c.execute(text("INSERT INTO rooms (hotel_id, number, floor, room_type, created_by, updated_by) "
                                     "VALUES (:h, :number, :floor, :room_type, :by, :by) RETURNING id"),
                                body.model_dump() | {"h": me.hotel_id, "by": str(me.user_id)}).scalar_one()  # fmt: skip
            note(c, me, "room_added", "rooms", room_id, body.model_dump())
            add_event(c, me.hotel_id, "room_needs_cleaning", f"needs_cleaning:{room_id}:1", {"room_id": room_id}, by=str(me.user_id))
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


def unused_now(c, me: Me, room_id):
    """The locked room when nobody is in it, booked it or is expected; otherwise the reason why not. Nothing is ever cancelled or moved here."""
    # The website's own lock (api/website.py): no booking can take this room between the check and the change.
    c.execute(text("SELECT pg_advisory_xact_lock(hashtext('website'), hashtext(:h))"), {"h": str(me.hotel_id)})
    c.execute(text("SELECT 1 FROM rooms WHERE hotel_id = :h AND id = :r FOR UPDATE"), {"h": me.hotel_id, "r": room_id})
    r = c.execute(text(f"SELECT r.number, r.floor, r.room_type, r.turned_off, r.version, {IN_USE} FROM rooms r WHERE r.hotel_id = :h AND r.id = :r"),
                  {"h": me.hotel_id, "r": room_id}).first()  # fmt: skip
    if r is None:
        raise fail(404, "NOT_FOUND", "Room not found.")
    if r.guest:
        raise fail(409, "GUEST_IN_ROOM", "A guest is in this room.")
    if r.booked:
        raise fail(409, "ROOM_BOOKED", f"This room has {r.booked} future booking(s). Move or cancel them first.")
    if r.expected:
        raise fail(409, "GUEST_EXPECTED", "The front desk expects a guest in this room.")
    return r


class SwitchIn(BaseModel):
    on: bool = Field(strict=True)


@router.post("/rooms/{room_id}/switch", status_code=204)
def switch_room(room_id: uuid.UUID, body: SwitchIn, me: Me = ADMIN) -> None:
    """Off: not on the website, not on the staff's lists, no cleaner (agent #1 takes an open task back). Its history stays. On: as before."""
    with hotel_tx(me.hotel_id) as c:
        if body.on:
            r = c.execute(text("SELECT turned_off, version FROM rooms WHERE hotel_id = :h AND id = :r FOR UPDATE"), {"h": me.hotel_id, "r": room_id}).first()
            if r is None:
                raise fail(404, "NOT_FOUND", "Room not found.")
        else:
            r = unused_now(c, me, room_id)
        if r.turned_off != body.on:
            return  # already so: a double click
        c.execute(text("UPDATE rooms SET turned_off = :off, version = version + 1, updated_at = now(), updated_by = :by WHERE hotel_id = :h AND id = :r"),
                  {"off": not body.on, "h": me.hotel_id, "r": room_id, "by": str(me.user_id)})  # fmt: skip
        name = "room_turned_on" if body.on else "room_turned_off"
        note(c, me, name, "rooms", room_id, {"turned_off": not body.on}, {"turned_off": body.on})
        add_event(c, me.hotel_id, name, f"switch:{room_id}:{r.version}", {"room_id": room_id}, by=str(me.user_id))


@router.delete("/rooms/{room_id}", status_code=204)
def delete_room(room_id: uuid.UUID, me: Me = ADMIN) -> None:
    """Only a room that was never used (migration 0031 says what counts). A used one can be turned off."""
    used = fail(409, "ROOM_HAS_HISTORY", "Has history. Turn off instead.")
    try:
        with hotel_tx(me.hotel_id) as c:
            r = unused_now(c, me, room_id)
            note(c, me, "room_deleted", "rooms", room_id, {}, {"number": r.number, "floor": r.floor, "room_type": r.room_type})
            if not c.execute(text("SELECT delete_unused_room(:r)"), {"r": room_id}).scalar_one():
                raise used
    except IntegrityError:  # a repair or a lost item was saved in the same moment
        raise used from None


@router.get("/guest-qr")
def guest_qr(me: Me = Depends(require("admin", "manager"))) -> list[dict]:
    """Each room's QR token, to print the stickers (api/guest.py). Plain text so it can be printed again."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            "SELECT id AS room_id, number, floor, guest_token AS token, occupancy IN ('occupied', 'due_out') AS accepting FROM rooms WHERE hotel_id = :h "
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
    """Add-only: a new version row; agent #4 reads the newest. R1, R4, R5, R6 always stay on (database check).
    Nothing to change = no new version, so the history has one line per real change."""
    try:
        with hotel_tx(me.hotel_id) as c:
            old = c.execute(text(LATEST), {"h": me.hotel_id}).mappings().first()
            new = (dict.fromkeys(("R1", "R3", "R4", "R5", "R6"), True) | {"R2": False} | (old["rules"] if old else {})
                   | body.model_dump(exclude_none=True))  # fmt: skip
            if old and new == old["rules"]:
                return dict(old)
            version = (old["version"] if old else 0) + 1
            row_id = c.execute(text("INSERT INTO readiness_rule_sets (hotel_id, version, rules, created_by, updated_by) "
                                    "VALUES (:h, :v, CAST(:rules AS jsonb), :by, :by) RETURNING id"),
                               {"h": me.hotel_id, "v": version, "rules": json.dumps(new), "by": str(me.user_id)}).scalar_one()  # fmt: skip
            note(c, me, "rules_changed", "readiness_rule_sets", row_id, {"version": version} | new,
                 old and {"version": old["version"]} | old["rules"])
    except IntegrityError:  # someone else saved a version at the same moment
        raise fail(409, "TRY_AGAIN", "Someone changed the rules just now. Please try again.") from None
    return {"version": version, "rules": new}


@router.get("/rules/history")
def rules_history(page: int = Query(1, ge=1, le=100_000), me: Me = ADMIN) -> dict:
    """Who switched which rule, newest first, 10 at a time. It is the rule table itself: hk_app may only read it and add to it
    (migration 0008), so nobody can edit or delete a line. who and changes are empty for what the setup saved, not a person."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text(
            "SELECT s.version, s.at, u.display_name AS who, s.rules, s.before FROM (SELECT version, created_at AS at, created_by, rules, "
            "lag(rules) OVER (ORDER BY version) AS before FROM readiness_rule_sets WHERE hotel_id = :h) s "
            "LEFT JOIN users u ON u.hotel_id = :h AND u.id::text = s.created_by ORDER BY s.version DESC LIMIT 11 OFFSET :skip"),
            {"h": me.hotel_id, "skip": (page - 1) * 10}).all()  # fmt: skip
    return {"more": len(rows) > 10, "items": [
        {"version": r.version, "at": r.at, "who": r.who,
         "changes": [{"rule": k, "on": r.rules[k]} for k in ("R2", "R3") if r.before and r.before[k] != r.rules[k]]} for r in rows[:10]]}  # fmt: skip


@router.get("/checklist")
def checklist(me: Me = ADMIN) -> list[dict]:
    """View only in the POC: the fixed list every cleaner ticks (P3-T02)."""
    return [{"id": i, "must": m} for i, m in CHECKLIST]
