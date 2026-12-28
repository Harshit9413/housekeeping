"""Requests from the public hotel website (/hotel). Code only, no AI.

A guest books a room or writes a message (no login). The front desk sees it, answers by email and presses Done.
A booking gets free rooms picked right away and one short email. If too few rooms are free, none is picked and the
front desk answers. No room status changes and nothing is paid.
The name and email go only to the front desk and manager of that hotel, and to the mail server. Never logged or sent back.
"""

import os
import re
import smtplib
import ssl
import uuid
from datetime import date, datetime
from email.message import EmailMessage
from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text

from api.auth import NO_NUL, Me, fail, open_hotel, require
from db import engine, hotel_tx, set_hotel

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1")
desk = require("front_desk", "manager")
# ponytail: one limit for the whole website. Limit per visitor when real guests use it.
PER_HOUR = 30
MAX_NIGHTS, MAX_AHEAD = 30, 365  # days
_PART = r"[^\s@.,;:<>()\"\x00-\x1f\x7f]+"  # between the dots of an email; no comma or bracket, so it is always one address
EMAIL = rf"^{_PART}(\.{_PART})*@{_PART}(\.{_PART})+$"
FIELDS = ("kind", "name", "email", "message", "room_type", "arrive", "leave", "rooms", "adults", "children")
# Anyone can type any name next to any email, so a name that could carry a link, a number or hidden characters is not mailed.
ODD_NAME = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b\u200e\u200f\u2028-\u202e\u2066-\u2069\d/\\:@<>。]|\w\.\w{2}")
# Rooms free for the whole stay. ponytail: knows only website bookings and the next expected guest (arrival_at),
# not bookings made elsewhere. Read the hotel's own booking system when one is connected.
FREE_ROOMS = """
SELECT r.id, r.number FROM rooms r JOIN hotels h ON h.id = r.hotel_id
WHERE r.hotel_id = :h AND (CAST(:room_type AS text) IS NULL OR r.room_type = :room_type)
  AND r.condition NOT IN ('out_of_order', 'out_of_service')
  AND (r.occupancy = 'vacant' OR :arrive > :today)
  AND (r.arrival_at IS NULL OR (r.arrival_at AT TIME ZONE h.time_zone)::date NOT BETWEEN :arrive AND CAST(:leave AS date) - 1)
  AND NOT EXISTS (SELECT 1 FROM repairs p WHERE p.hotel_id = r.hotel_id AND p.room_id = r.id AND p.blocks_room AND p.fixed_at IS NULL)
  AND NOT EXISTS (SELECT 1 FROM website_requests w WHERE w.hotel_id = r.hotel_id AND w.arrive < :leave AND w.leave > :arrive
                  AND r.id = ANY(w.room_ids))
ORDER BY r.occupancy <> 'vacant', r.number LIMIT :rooms"""


def words(n: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=n, pattern=NO_NUL)]


class Guest(BaseModel):
    name: words(80)
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=EMAIL)]


class RoomIn(Guest):
    kind: Literal["room"]
    room_type: Literal["standard", "regular", "deluxe"] | None = None
    arrive: date
    leave: date
    rooms: int = Field(ge=1, le=9, strict=True)
    adults: int = Field(ge=1, le=9, strict=True)
    children: int = Field(ge=0, le=9, strict=True)


class MessageIn(Guest):
    kind: Literal["message"]
    message: words(1000)


class WebsiteRequest(BaseModel):
    id: uuid.UUID
    created_at: datetime
    kind: str
    name: str
    email: str
    message: str | None
    room_type: str | None
    arrive: date | None
    leave: date | None
    rooms: int | None
    adults: int | None
    children: int | None
    room_numbers: list[str] | None  # the rooms picked; none = the front desk must find one
    mail: Literal["sent", "failed"] | None


class Sent(BaseModel):
    rooms: list[str]  # room numbers; empty = nothing is booked
    mail: bool  # an email is on its way


def send_mail(hotel_id: uuid.UUID, request_id: uuid.UUID, hotel: str, body: RoomIn, rooms: list[str]) -> None:
    """Runs after the answer is sent, so a slow mail server never holds up the guest or the booking."""
    name = "guest" if ODD_NAME.search(body.name) else body.name
    stay = f"{body.arrive:%d %B %Y} to {body.leave:%d %B %Y}"
    if rooms:
        subject = f"Your room at {hotel} is booked"
        lines = f"Good news, your booking is in: room {', '.join(rooms)}, {stay}.\nThere is nothing to pay now. We can't wait to welcome you!"
    else:
        subject = f"We have your request at {hotel}"
        lines = f"Thank you for asking about {stay}.\nNo room is booked yet. Our front desk is looking and will write to you soon."
    try:
        msg = EmailMessage()
        msg["Subject"], msg["From"], msg["To"] = subject, os.environ.get("HK_SMTP_FROM") or "hotel@example.test", body.email
        msg.set_content(f"Dear {name},\n\n{lines}\n\nWarm wishes,\n{hotel}\n")
        host, port, user = os.environ["HK_SMTP_HOST"], int(os.environ.get("HK_SMTP_PORT") or 587), os.environ.get("HK_SMTP_USER")
        tls = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, timeout=10, context=tls) if port == 465 else smtplib.SMTP(host, port, timeout=10) as s:
            if user:
                if port != 465:
                    s.starttls(context=tls)  # never send the password in the open
                s.login(user, os.environ.get("HK_SMTP_PASSWORD", ""))
            s.send_message(msg, to_addrs=[body.email])
        state = "sent"
    except Exception as e:  # any mail trouble: the booking stays, the front desk sees "failed"
        log.warning("booking_mail_failed", website_request=str(request_id), error=type(e).__name__)  # the text may hold the email
        state = "failed"
    with hotel_tx(hotel_id) as c:
        c.execute(text("UPDATE website_requests SET mail = :m WHERE id = :i AND hotel_id = :h"), {"m": state, "i": request_id, "h": hotel_id})


def site_hotel(c) -> uuid.UUID:
    """The hotel this website belongs to; the rest of the transaction sees only that hotel."""
    hotel = open_hotel(c) or c.execute(text("SELECT hotel_of_website()")).scalar()
    if not hotel:
        raise fail(404, "NOT_FOUND", "This website has no hotel yet.")
    set_hotel(c, hotel)
    return hotel


def check_stay(today: date, arrive: date, leave: date) -> None:
    if not today <= arrive < leave:
        raise fail(400, "BAD_INPUT", "Check-in must be today or later, and check-out after check-in.")
    if (arrive - today).days > MAX_AHEAD or (leave - arrive).days > MAX_NIGHTS:
        raise fail(400, "BAD_INPUT", f"Book up to {MAX_NIGHTS} nights, at most {MAX_AHEAD} days ahead.")


@router.get("/website/free")
def free_types(arrive: date, leave: date, rooms: Annotated[int, Query(ge=1, le=9)]) -> list[Literal["standard", "regular", "deluxe", "any"]]:
    """What can be booked for this stay; "any" = enough rooms when the types are mixed. Holds nothing.
    Public, so it never tells how many rooms are free or which."""
    with engine().begin() as c:
        hotel = site_hotel(c)
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": hotel}).scalar_one()
        check_stay(today, arrive, leave)
        ask = {"h": hotel, "today": today, "arrive": arrive, "leave": leave, "rooms": rooms}
        return [k for k in ("standard", "regular", "deluxe", "any")
                if len(c.execute(text(FREE_ROOMS), ask | {"room_type": None if k == "any" else k}).all()) == rooms]  # fmt: skip


@router.post("/website/requests")
def send(body: Annotated[RoomIn | MessageIn, Field(discriminator="kind")], after: BackgroundTasks) -> Sent:
    with engine().begin() as c:
        hotel = site_hotel(c)
        c.execute(text("SELECT pg_advisory_xact_lock(hashtext('website'), hashtext(:h))"), {"h": str(hotel)})
        n, today, hotel_name = c.execute(text("SELECT (SELECT count(*) FROM website_requests w WHERE w.hotel_id = h.id "
                                  "AND w.created_at > now() - interval '1 hour'), (now() AT TIME ZONE h.time_zone)::date, h.name "
                                  "FROM hotels h WHERE h.id = :h"), {"h": hotel}).one()  # fmt: skip
        if n >= PER_HOUR:
            raise fail(429, "TOO_MANY", "Too many requests in the last hour. Please try again later.")
        if body.kind == "room":
            check_stay(today, body.arrive, body.leave)
        row = dict.fromkeys(FIELDS) | body.model_dump()
        free = c.execute(text(FREE_ROOMS), row | {"h": hotel, "today": today}).all() if body.kind == "room" else []
        if body.kind == "room" and len(free) < body.rooms:
            free = []  # all or nothing: half a booking helps nobody
        rid = c.execute(text(f"INSERT INTO website_requests (hotel_id, {', '.join(FIELDS)}, room_ids, created_by, updated_by) "
                             f"VALUES (:h, {', '.join(':' + f for f in FIELDS)}, :room_ids, 'website', 'website') RETURNING id"),
                        row | {"h": hotel, "room_ids": [r.id for r in free] or None}).scalar_one()  # fmt: skip
    numbers = [r.number for r in free]
    mail = body.kind == "room" and bool(os.environ.get("HK_SMTP_HOST"))
    if mail:
        after.add_task(send_mail, hotel, rid, hotel_name, body, numbers)
    return Sent(rooms=numbers, mail=mail)


@router.get("/website/requests")
def open_requests(me: Me = Depends(desk)) -> list[WebsiteRequest]:
    """What the front desk still has to answer, oldest first."""
    with hotel_tx(me.hotel_id) as c:
        return [WebsiteRequest(**r) for r in c.execute(
            text(f"SELECT id, created_at, {', '.join(FIELDS)}, mail, (SELECT array_agg(r.number ORDER BY r.number) FROM rooms r "
                 "WHERE r.hotel_id = w.hotel_id AND r.id = ANY(w.room_ids)) AS room_numbers FROM website_requests w "
                 "WHERE hotel_id = :h AND status = 'open' ORDER BY created_at, id"), {"h": me.hotel_id}).mappings()]  # fmt: skip


@router.post("/website/requests/{request_id}/done", status_code=204)
def done(request_id: uuid.UUID, me: Me = Depends(desk)) -> None:
    with hotel_tx(me.hotel_id) as c:
        ids = {"i": request_id, "h": me.hotel_id}
        status = c.execute(text("SELECT status FROM website_requests WHERE id = :i AND hotel_id = :h FOR UPDATE"), ids).scalar()
        if not status:
            raise fail(404, "NOT_FOUND", "There is no such request.")
        if status != "open":
            raise fail(409, "WRONG_STATE", "This request is already done.")
        c.execute(text("UPDATE website_requests SET status = 'done', done_at = now(), updated_at = now(), updated_by = :u "
                       "WHERE id = :i AND hotel_id = :h"), ids | {"u": str(me.user_id)})  # fmt: skip
