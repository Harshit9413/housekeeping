"""Requests from the public hotel website (/hotel). Code only, no AI.

A guest books a room or writes a message (no login). The front desk sees it, answers by email and presses Done.
A booking gets free rooms picked right away and one email. A message sends two: a thank-you to the guest, and the message to the hotel. If too few rooms are free, none is picked and the
front desk answers. No room status changes and nothing is paid.
The guest gets a private code (in the email link, after the #): it shows the booking and cancels it. Only its hash is saved,
and it travels in the POST body, never in a URL, so it is not in request logs.
The name and email go only to the front desk and manager of that hotel, and to the mail server. Never logged or sent back.
"""

import hashlib
import json
import os
import re
import secrets
import unicodedata
import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import AfterValidator, BaseModel, BeforeValidator, Field, StringConstraints, ValidationError
from sqlalchemy import text

from api.auth import NO_NUL, Me, audit, fail, open_hotel, require
from api.mails import deliver, letter
from db import engine, hotel_tx, set_hotel
from db.events import add_event
from db.rooms import DUE_IN, OUT

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1")
desk = require("front_desk", "manager")
# ponytail: one limit for the whole website. Limit per visitor when real guests use it.
PER_HOUR = 30
MESSAGES_PER_HOUR = 3  # from one email address
FIRST_NUMBER = 1001  # booking numbers start here in each hotel
MAX_NIGHTS, MAX_AHEAD = 30, 365  # days
REPEAT_SECONDS = 120  # the very same request without a free room again within this time is a repeated send
GUESTS_PER_ROOM = 2  # every type, children count too; the website says the same (HotelShell.tsx)
FIND_WAIT = "interval '15 minutes'"  # one "find my booking" email per address in this time
LINK_DAYS = 30  # the private link stops working this long after check-out
_PART = r"[^\s@.,;:<>()\"\x00-\x1f\x7f]+"  # between the dots of an email; no comma or bracket, so it is always one address
EMAIL = rf"^{_PART}(\.{_PART})*@{_PART}(\.{_PART})+$"
FIELDS = ("kind", "name", "email", "message", "topic", "room_type", "arrive", "leave", "rooms", "adults", "children", "extras")
EXTRAS = {"pickup": "airport pickup", "early_checkin": "early check-in"}
TYPES = {"standard": "Standard Room", "regular": "Regular Suite", "deluxe": "Suite Deluxe"}  # as on the website (en.json; a test compares them)
TOPICS = {None: "Message", "table": "Table booking request", "spa": "Spa booking request"}
# Anyone can type any name next to any email, so a name that could carry a link, a number or hidden characters is not mailed.
ODD_NAME = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b\u200e\u200f\u2028-\u202e\u2066-\u2069\d/\\:@<>。]|\w\.\w{2}")
# Rooms free for the whole stay; with "any room" the cheapest type first. ponytail: knows only website bookings and the next expected guest (arrival_at),
# not bookings made elsewhere. Read the hotel's own booking system when one is connected.
FREE_ROOMS = f"""
SELECT r.id, r.number, r.room_type FROM rooms r JOIN hotels h ON h.id = r.hotel_id
WHERE r.hotel_id = :h AND (CAST(:room_type AS text) IS NULL OR r.room_type = :room_type)
  AND r.room_type IN ('standard', 'regular', 'deluxe')  -- the types that have a price
  AND NOT {OUT}
  AND (r.occupancy = 'vacant' OR :arrive > :today)
  AND (r.arrival_at IS NULL OR (r.arrival_at AT TIME ZONE h.time_zone)::date NOT BETWEEN :arrive AND CAST(:leave AS date) - 1)
  AND NOT EXISTS (SELECT 1 FROM website_requests w WHERE w.hotel_id = r.hotel_id AND w.cancelled_at IS NULL
                  AND w.arrive < :leave AND w.leave > :arrive
                  AND r.id = ANY(w.room_ids))
ORDER BY (CAST(:rates AS jsonb)->>r.room_type)::int, r.occupancy <> 'vacant', r.number LIMIT :rooms"""


def words(n: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=n, pattern=NO_NUL)]


Rate = Annotated[int, Field(ge=1, le=1_000_000, strict=True)]


class Prices(BaseModel):
    """Set by the admin (api/admin.py), saved in hotels.settings. Whole units of the currency."""
    currency: Literal["INR", "USD", "EUR", "GBP", "AED"]
    standard: Rate  # one room, one night
    regular: Rate
    deluxe: Rate
    pickup: Rate | None  # one price per booking; none = the hotel does not offer it
    early_checkin: Rate | None
    free_cancel_days: int = Field(ge=1, le=60, strict=True)  # days before arrival; at least 1, so nobody cancels a stay that has begun
    last_pickup: Rate | None = None  # the price an extra had before it was turned off. For the admin only; the server fills it in.
    last_early_checkin: Rate | None = None


def optional(kind):
    """An empty box in the admin form means: we do not have this."""
    return Annotated[kind | None, BeforeValidator(lambda v: v.strip() or None if isinstance(v, str) else v)]


Clock = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class HotelContact(BaseModel):
    """Set by the admin, saved in hotels.settings. None = left out on the website and in emails, never made up."""
    phone: optional(Annotated[str, StringConstraints(pattern=r"^\+?[0-9][0-9 ()-]{4,28}$")]) = None
    address: optional(Annotated[str, StringConstraints(max_length=200, pattern=r"^[^\x00-\x1f\x7f]*$")]) = None
    email: optional(Annotated[str, StringConstraints(max_length=120, pattern=EMAIL)]) = None  # the front desk
    check_in: optional(Clock) = None
    check_out: optional(Clock) = None
    messages_to: optional(Annotated[str, StringConstraints(max_length=120, pattern=EMAIL)]) = None  # gets guest messages; none = the front desk. Never public


class Contact(HotelContact):
    name: str


def contact_of(c, hotel) -> Contact:
    name, saved = c.execute(text("SELECT name, settings->'contact' FROM hotels WHERE id = :h"), {"h": hotel}).one()
    try:
        return Contact(**(saved or {}) | {"name": name})
    except (ValidationError, TypeError):  # damaged by hand: the site and the emails go on without it
        log.error("hotel_contact_damaged", hotel=str(hotel))
        return Contact(name=name)


# Made-up numbers, so the demo shows something. The website and the email call them samples until the admin saves real ones.
SAMPLE = Prices(currency="INR", standard=4500, regular=7500, deluxe=12000, pickup=1500, early_checkin=1000, free_cancel_days=2)


def prices_of(c, hotel) -> tuple[Prices, bool]:
    """(prices, are they only samples)"""
    saved = c.execute(text("SELECT settings->'website' FROM hotels WHERE id = :h"), {"h": hotel}).scalar()
    try:
        return (Prices(**saved), False) if saved else (SAMPLE, True)
    except (ValidationError, TypeError):  # damaged by hand, or a new field: the site stays up and the admin can save again
        log.error("website_prices_damaged", hotel=str(hotel))
        return SAMPLE, True


def free_rooms(c, hotel, p: Prices, today: date, arrive: date, leave: date, rooms: int, room_type: str | None):
    """Exactly `rooms` free rooms, or none: half a booking helps nobody."""
    found = c.execute(text(FREE_ROOMS), {"h": hotel, "today": today, "arrive": arrive, "leave": leave, "rooms": rooms,
                                         "room_type": room_type, "rates": p.model_dump_json()}).all()  # fmt: skip
    return found if len(found) == rooms else []


def price(p: Prices, rooms, nights: int, extras=()) -> int:
    return sum(getattr(p, r.room_type) for r in rooms) * nights + sum(getattr(p, e) for e in extras)


Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120, pattern=EMAIL)]


def real_name(name: str) -> str:
    """Letters of any language (with their marks), spaces and . ' ’ -; at least 2 letters. The website has the same rule (nameError in
    HotelShell.tsx); tests/names.json checks both. Only for new requests: names already saved stay as they are."""
    # \u200c and \u200d are invisible joiners that some Hindi and Persian names need
    if sum(ch.isalpha() for ch in name) < 2 or not all(unicodedata.category(ch)[0] in "LM" or ch in " .'’-\u200c\u200d" for ch in name):
        raise ValueError("not a name")
    return name


class Guest(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=50), AfterValidator(real_name)]
    email: Email


class RoomIn(Guest):
    kind: Literal["room"]
    room_type: Literal["standard", "regular", "deluxe"] | None = None
    arrive: date
    leave: date
    rooms: int = Field(ge=1, le=9, strict=True)
    adults: int = Field(ge=1, le=9, strict=True)
    children: int = Field(ge=0, le=9, strict=True)
    extras: set[Literal["pickup", "early_checkin"]] = set()  # asked for; the front desk confirms them
    shown_total: int | None = None  # the price on the guest's screen, extras included. Never saved, only compared.
    shown_currency: str | None = Field(None, max_length=3)
    another: bool = Field(False, strict=True)  # the guest has a booking for these dates and wants one more. Never saved.


def real_message(message: str) -> str:
    """At least 10 characters with a letter of any language. The website has the same rule (HotelShell.tsx)."""
    if len(message) < 10 or not any(ch.isalpha() for ch in message):
        raise ValueError("too short")
    return message


class MessageIn(Guest):
    kind: Literal["message"]
    message: Annotated[words(1000), AfterValidator(real_message)]
    topic: Literal["table", "spa"] | None = None  # which button opened the form; none = the contact page


class WebsiteRequest(BaseModel):
    id: uuid.UUID
    created_at: datetime
    kind: str
    name: str
    email: str
    message: str | None
    topic: str | None
    room_type: str | None
    arrive: date | None
    leave: date | None
    rooms: int | None
    adults: int | None
    children: int | None
    room_numbers: list[str] | None  # the rooms picked; none = the front desk must find one
    mail: Literal["sent", "failed", "guest_only", "hotel_only"] | None  # the last two: a message, where two emails go out
    booking_number: str | None
    extras: list[str] | None
    total: int | None
    currency: str | None
    cancelled_at: datetime | None
    checked_in_at: datetime | None
    checked_out_at: datetime | None
    due_in: bool  # the guest can be checked in now
    not_ready: list[str] | None  # of its rooms: not cleaned and checked yet


class Sent(BaseModel):
    rooms: list[str]  # room numbers; empty = nothing is booked
    mail: bool  # an email is on its way
    total: int | None
    currency: str | None
    token: str | None  # opens /hotel/booking/#<token>; only this visitor gets it
    booking_number: str | None = None
    can_cancel: bool = False  # online, now


class Booking(BaseModel):
    """What the guest sees behind the private link."""
    status: Literal["booked", "waiting", "answered", "cancelled"]  # answered: no room here, the front desk wrote to the guest
    name: str
    room_type: str | None
    arrive: date
    leave: date
    rooms: int
    adults: int
    children: int
    room_numbers: list[str] | None
    extras: list[str]
    total: int | None
    currency: str | None
    cancel_until: date | None
    can_cancel: bool
    booking_number: str | None


def booking_code(n: int) -> str:
    return f"BK-{n}"


def can_cancel(r) -> bool:
    """The one rule for the website, the emails and the cancel itself. r: a website_requests row with the hotel's `today`."""
    last = r["cancel_until"] if r["room_ids"] else r["arrive"]  # without a room there is nothing to be late for, until the stay starts
    return not r["cancelled_at"] and not r["checked_in_at"] and last is not None and r["today"] <= last


def link(token: str) -> str:
    # From our own setting, never from the request: a fake Host or Origin must not put another website in an email.
    return f"{(os.environ.get('HK_SITE_URL') or 'http://localhost:5173').rstrip('/')}/hotel/booking/#{token}"


LATE = "Your stay is too close to cancel online. Please contact the front desk"
GUEST_ROW = "SELECT w.*, (now() AT TIME ZONE h.time_zone)::date AS today, w.created_at AT TIME ZONE h.time_zone AS sent_at FROM website_requests w JOIN hotels h ON h.id = w.hotel_id"


def day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def clock(t: str) -> str:
    """15:34 -> 3:34 PM. The same format as the pages (web/src/dates.ts)."""
    return f"{datetime.strptime(t[:5], '%H:%M'):%-I:%M %p}"


def button(r, token: str) -> tuple[str, str]:
    what = "booking" if r["room_ids"] else "request"
    return f"{'See or cancel' if can_cancel(r) else 'See'} your {what}", link(token)


def late_text(hotel: Contact) -> str:
    ways = [w for w in (hotel.phone and f"phone {hotel.phone}", hotel.email and f"email {hotel.email}") if w]
    return f"{LATE}{': ' + ' or '.join(ways) if ways else ''}."


def booking_letter(hotel: Contact, r, rooms, token: str, sample: bool) -> tuple[str, tuple[str, str]]:
    """(subject, email) from the saved row: nothing is priced again here. rooms: (number, type) of each room picked."""
    hello = f"Dear {'guest' if ODD_NAME.search(r['name']) else r['name']},"
    number = r["booking_no"] and booking_code(r["booking_no"])
    rates, cur = r["rates"] or {}, r["currency"]
    types = [t for t in TYPES if t in {x.room_type for x in rooms}]
    each = " per room" if len(rooms) > 1 else ""
    kinds = [f"{TYPES[t]}{f' x {n}' if (n := sum(x.room_type == t for x in rooms)) != len(rooms) else ''}" for t in types]
    nightly = [(f"{TYPES[t]}: " if len(types) > 1 else "") + f"{cur} {rates[t]:,}{each}" for t in types if t in rates]
    rows = [
        ("Booking number" if rooms else "Request number", number),
        ("Guest name", None if ODD_NAME.search(r["name"]) else r["name"]),
        ("Room type", "\n".join(kinds) if rooms else TYPES.get(r["room_type"], "Any room")),
        ("Room number", ", ".join(x.number for x in rooms)),
        ("Rooms", r["rooms"]), ("Adults", r["adults"]), ("Children", r["children"]),
        ("Check-in", day(r["arrive"]) + (f", from {clock(hotel.check_in)}" if hotel.check_in else "")),
        ("Check-out", day(r["leave"]) + (f", by {clock(hotel.check_out)}" if hotel.check_out else "")),
        ("Nights", (r["leave"] - r["arrive"]).days),
        ("Price per night", "\n".join(nightly)),
        *((f"{EXTRAS[e].capitalize()} (requested)", f"{cur} {rates[e]:,}" if e in rates else "The front desk will confirm it") for e in r["extras"] or ()),
        ("Total", r["total"] is not None and f"{cur} {r['total']:,}{' (sample price for this demo website)' if sample else ''}" or None),
    ]  # fmt: skip
    after = ["Extras are requests. The front desk will confirm them with you."] if r["extras"] else []
    if not rooms:
        return f"We have your request at {hotel.name}", letter(hotel, "We have your request", hello, [
            "No room is booked yet. Our front desk is looking and will write to you soon."], rows, after, [button(r, token)])  # fmt: skip
    after.append(f"Free cancellation until {day(r['cancel_until'])}." if can_cancel(r) else late_text(hotel))
    after.append("Keep the link below private: it opens your booking.")
    return f"Your room at {hotel.name} is booked{f' ({number})' if number else ''}", letter(hotel, "Your room is booked", hello, [
        "Good news, your booking is in. There is nothing to pay now. We can't wait to welcome you!"], rows, after, [button(r, token)])  # fmt: skip


def message_letters(hotel: Contact, r) -> list[tuple[str, tuple[str, str]]]:
    """[to the guest, to the hotel]. The guest's own words never go to the typed address: anyone could send spam with them."""
    what = TOPICS[r["topic"]]
    hello = f"Dear {'guest' if ODD_NAME.search(r['name']) else r['name']},"
    booked = ["Nothing is booked until the front desk confirms it."] if r["topic"] else []
    return [
        (f"{hotel.name}: we have received your message", letter(hotel, "Thank you, we have received your message", hello, [
            "Our front desk will read it and answer you.", *booked], [("Request type", what)])),
        (f"{what} from the website", letter(hotel, f"New {what[0].lower()}{what[1:]} from the website", "Hello,", ["Press Reply to answer the guest."], [
            ("Request type", what), ("Name", r["name"]), ("Email", r["email"]), ("Message", r["message"]), ("Sent", f"{day(r['sent_at'])}, {r['sent_at']:%-I:%M %p}")])),
    ]  # fmt: skip


def send_mail(hotel_id: uuid.UUID, request_id: uuid.UUID, token: str | None, sample: bool) -> None:
    """Runs after the answer is sent, so a slow mail server never holds up the guest or the booking."""
    with hotel_tx(hotel_id) as c:
        hotel, ids = contact_of(c, hotel_id), {"i": request_id, "h": hotel_id}
        r = c.execute(text(f"{GUEST_ROW} WHERE w.id = :i AND w.hotel_id = :h"), ids).mappings().one()
        rooms = c.execute(text("SELECT number, room_type FROM rooms WHERE hotel_id = :h AND id = ANY(:rooms) ORDER BY number"),
                          ids | {"rooms": r["room_ids"] or []}).all()  # fmt: skip
    if r["kind"] == "room":
        subject, body = booking_letter(hotel, r, rooms, token, sample)
        state = "sent" if deliver(r["email"], subject, body, hotel.name, str(request_id), hotel.email) else "failed"
    else:
        (thanks, to_guest), (subject, to_hotel) = message_letters(hotel, r)
        guest = deliver(r["email"], thanks, to_guest, hotel.name, str(request_id), hotel.email)
        inbox = hotel.messages_to or hotel.email
        desk_has_it = bool(inbox) and deliver(inbox, subject, to_hotel, hotel.name, str(request_id), r["email"])
        state = {(True, True): "sent", (True, False): "guest_only", (False, True): "hotel_only"}.get((guest, desk_has_it), "failed")
    with hotel_tx(hotel_id) as c:
        c.execute(text("UPDATE website_requests SET mail = :m WHERE id = :i AND hotel_id = :h"), ids | {"m": state})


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


def cancel_day(p: Prices, today: date, arrive: date) -> date | None:
    """The last day to cancel free of charge. None = already too late."""
    d = arrive - timedelta(days=p.free_cancel_days)
    return d if d >= today else None


@router.get("/website/hotel")
def hotel_contact() -> dict:
    """Public: the hotel's name and how to reach it. Not who receives the messages."""
    with engine().begin() as c:
        return contact_of(c, site_hotel(c)).model_dump(exclude={"messages_to"})


@router.get("/website/prices")
def prices() -> dict:
    """Public: the hotel's price list and cancel rule, and its date today (the guest's clock may be a day off)."""
    with engine().begin() as c:
        hotel = site_hotel(c)
        p, sample = prices_of(c, hotel)
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": hotel}).scalar_one()
        return p.model_dump(exclude={"last_pickup", "last_early_checkin"}) | {"sample": sample, "today": today}


@router.get("/website/free")
def free_types(arrive: date, leave: date, rooms: Annotated[int, Query(ge=1, le=9)]) -> dict:
    """What can be booked for this stay, with the total price of each; "any" = enough rooms when the types are mixed. Holds nothing.
    Public: never which rooms. (Asking for 1, 2, 3... rooms does show how many are free, as on any booking site.)"""
    with engine().begin() as c:
        hotel = site_hotel(c)
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": hotel}).scalar_one()
        check_stay(today, arrive, leave)
        p, sample = prices_of(c, hotel)
        found = {k: free_rooms(c, hotel, p, today, arrive, leave, rooms, None if k == "any" else k)
                 for k in ("standard", "regular", "deluxe", "any")}  # fmt: skip
        nights = (leave - arrive).days
        return {"currency": p.currency, "sample": sample, "extras": {e: getattr(p, e) for e in EXTRAS if getattr(p, e) is not None},
                "nights": nights, "cancel_until": cancel_day(p, today, arrive),
                "totals": {k: price(p, r, nights) for k, r in found.items() if r}}  # fmt: skip


@router.post("/website/requests")
def send(body: Annotated[RoomIn | MessageIn, Field(discriminator="kind")], after: BackgroundTasks) -> Sent:
    with engine().begin() as c:
        hotel = site_hotel(c)
        c.execute(text("SELECT pg_advisory_xact_lock(hashtext('website'), hashtext(:h))"), {"h": str(hotel)})
        n, today = c.execute(text("SELECT (SELECT count(*) FROM website_requests w WHERE w.hotel_id = h.id "
                                  "AND w.created_at > now() - interval '1 hour'), (now() AT TIME ZONE h.time_zone)::date "
                                  "FROM hotels h WHERE h.id = :h"), {"h": hotel}).one()  # fmt: skip
        if n >= PER_HOUR:
            raise fail(429, "TOO_MANY", "Too many requests in the last hour. Please try again later.")
        if body.kind == "message" and c.execute(text(
                "SELECT count(*) FROM website_requests WHERE hotel_id = :h AND kind = 'message' AND lower(email) = lower(:e) "
                "AND created_at > now() - interval '1 hour'"), {"h": hotel, "e": body.email}).scalar_one() >= MESSAGES_PER_HOUR:  # fmt: skip
            raise fail(429, "TOO_MANY_MESSAGES", "You have sent several messages in the last hour. Please try again later.")
        if body.kind == "room":
            check_stay(today, body.arrive, body.leave)
            if body.adults + body.children > body.rooms * GUESTS_PER_ROOM:
                raise fail(400, "TOO_MANY_GUESTS", f"Each room is for {GUESTS_PER_ROOM} guests, children included.")
        row = dict.fromkeys(FIELDS) | body.model_dump()
        p, sample = prices_of(c, hotel)
        extra: dict = {}
        token = None
        free = []
        if body.kind == "room":
            # The lock above lets one request in at a time, so of two sent together the second sees the first.
            # Only bookings that hold a room: a request without one must not hear "you already have a booking".
            # "Any room", on either side, matches every type. The answer says nothing about the booking it found.
            if not body.another and c.execute(text(
                    "SELECT 1 FROM website_requests WHERE hotel_id = :h AND cancelled_at IS NULL AND room_ids IS NOT NULL "
                    "AND lower(email) = lower(:email) AND arrive = :arrive AND leave = :leave "
                    "AND (room_type IS NULL OR CAST(:room_type AS text) IS NULL OR room_type = :room_type) LIMIT 1"),
                    row | {"h": hotel}).first():  # fmt: skip
                raise fail(409, "ALREADY_BOOKED", "You already have a booking for these dates. Do you want to book another room?")
            free = free_rooms(c, hotel, p, today, body.arrive, body.leave, body.rooms, body.room_type)
            gone = any(getattr(p, e) is None for e in body.extras)  # an extra the hotel stopped offering
            total = price(p, free, (body.leave - body.arrive).days, () if gone else body.extras) if free else None
            if gone or free and body.shown_total is not None and (body.shown_total, body.shown_currency) != (total, p.currency):
                raise fail(409, "PRICE_CHANGED", "The price has changed. Look at the new price, then send again.")
            token = secrets.token_hex(16)
            row["extras"] = sorted(body.extras)
            # The lock above lets one request in at a time, so no number is given twice.
            number = c.execute(text("SELECT coalesce(max(booking_no) + 1, :first) FROM website_requests WHERE hotel_id = :h"),
                               {"first": FIRST_NUMBER, "h": hotel}).scalar_one()  # fmt: skip
            extra = {"token_hash": hashed(token), "booking_no": number}
            # The very same request sent twice while no room was free (one with a room is caught above).
            if not body.another and c.execute(text("SELECT 1 FROM website_requests WHERE hotel_id = :h AND kind = 'room' AND cancelled_at IS NULL "
                              "AND created_at > now() - make_interval(secs => :s) AND name = :name AND lower(email) = lower(:email) "
                              "AND room_type IS NOT DISTINCT FROM CAST(:room_type AS text) AND arrive = :arrive AND leave = :leave "
                              "AND rooms = :rooms AND adults = :adults AND children = :children AND extras = CAST(:extras AS text[]) LIMIT 1"),
                         row | {"h": hotel, "s": REPEAT_SECONDS}).first():  # fmt: skip
                raise fail(409, "ALREADY_SENT", "We already have this booking.")
        if free:
            extra |= {"total": total, "currency": p.currency,
                      "cancel_until": body.arrive - timedelta(days=p.free_cancel_days),
                      "rates": json.dumps({k: getattr(p, k) for k in [*{r.room_type for r in free}, *body.extras]})}  # fmt: skip
        cols = (*FIELDS, *extra)
        rid = c.execute(text(f"INSERT INTO website_requests (hotel_id, {', '.join(cols)}, room_ids, created_by, updated_by) "
                             f"VALUES (:h, {', '.join(':' + f for f in cols)}, :room_ids, 'website', 'website') RETURNING id"),
                        row | extra | {"h": hotel, "room_ids": [r.id for r in free] or None}).scalar_one()  # fmt: skip
    numbers = [r.number for r in free]
    mail = bool(os.environ.get("HK_SMTP_HOST"))
    if mail:
        after.add_task(send_mail, hotel, rid, token, sample)
    return Sent(rooms=numbers, mail=mail, total=extra.get("total"), currency=extra.get("currency"), token=token,
                booking_number=booking_code(extra["booking_no"]) if token else None,
                can_cancel=body.kind == "room" and (not free or extra["cancel_until"] >= today))


class TokenIn(BaseModel):
    token: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


def hashed(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()  # no salt needed: the code is 128 random bits, not a password


def my_booking(c, token: str, lock: str = ""):
    """(the row, what the guest sees). Unknown code, or a stay that ended LINK_DAYS ago: 404."""
    hotel = site_hotel(c)
    r = c.execute(text("SELECT w.*, (SELECT array_agg(r.number ORDER BY r.number) FROM rooms r WHERE r.hotel_id = w.hotel_id "
                       "AND r.id = ANY(w.room_ids)) AS room_numbers, (now() AT TIME ZONE (SELECT time_zone FROM hotels WHERE id = :h))::date AS today "
                       f"FROM website_requests w WHERE w.hotel_id = :h AND (w.token_hash = :t OR w.found_hash = :t) {lock}"),
                  {"h": hotel, "t": hashed(token)}).mappings().first()  # fmt: skip
    if not r or r["today"] > r["leave"] + timedelta(days=LINK_DAYS):
        raise fail(404, "NOT_FOUND", "This booking link is not valid.")
    status = ("cancelled" if r["cancelled_at"] else "booked" if r["room_ids"] else "answered" if r["status"] == "done" else "waiting")
    return r, Booking(**dict(r) | {"extras": r["extras"] or [], "status": status, "can_cancel": can_cancel(r),
                                    "booking_number": r["booking_no"] and booking_code(r["booking_no"])})


def trace(c, r, action: str, after: dict, me: Me | None = None) -> None:
    """audit_log: what the row was before. Never the guest's name or email."""
    who = ("user", str(me.user_id)) if me else ("system", "website")
    audit(c, r["hotel_id"], action, r["id"], after, *who, table="website_requests",
          before={k: r[k] for k in ("status", "done_at", "updated_by", "cancelled_at")})  # fmt: skip


@router.post("/website/booking")
def see_booking(body: TokenIn) -> Booking:
    """Public: the private code is the key. No email address in the answer."""
    with engine().begin() as c:
        return my_booking(c, body.token)[1]


class FindIn(BaseModel):
    email: Email


def send_links(hotel: uuid.UUID, email: str) -> None:
    """New links for this address's coming stays, in one email to that address only."""
    with hotel_tx(hotel) as c:
        contact = contact_of(c, hotel)
        rows = c.execute(text(f"SELECT w.*, (now() AT TIME ZONE h.time_zone)::date AS today, coalesce(w.found_at > now() - {FIND_WAIT}, false) AS wait "
                              "FROM website_requests w JOIN hotels h ON h.id = w.hotel_id WHERE w.hotel_id = :h AND w.kind = 'room' "
                              "AND lower(w.email) = lower(:e) AND w.cancelled_at IS NULL AND w.leave >= (now() AT TIME ZONE h.time_zone)::date "
                              "ORDER BY w.arrive, w.id LIMIT 20 FOR UPDATE OF w"), {"h": hotel, "e": email}).mappings().all()  # fmt: skip
        if not rows or any(r["wait"] for r in rows):
            return
        stays, buttons = [], []
        for r in rows:
            token = secrets.token_hex(16)
            c.execute(text("UPDATE website_requests SET found_hash = :t, found_at = now() WHERE id = :i AND hotel_id = :h"),
                      {"t": hashed(token), "i": r["id"], "h": hotel})  # fmt: skip
            stay = f"{day(r['arrive'])} to {day(r['leave'])}"
            stays.append((booking_code(r["booking_no"]) if r["booking_no"] else "Stay", stay))
            label, url = button(r, token)
            buttons.append((f"{label}: {stay}" if len(rows) > 1 else label, url))
    body = letter(contact, "Your bookings", "Dear guest,", ["Keep these links private: anyone who has one can open and change the booking."], stays,
                  ["You did not ask for this? You can ignore this email."], buttons)
    if not deliver(email, f"Your bookings at {contact.name}", body, contact.name, str(rows[0]["id"]), contact.email):
        with hotel_tx(hotel) as c:  # it never arrived, so the guest may ask again at once
            c.execute(text("UPDATE website_requests SET found_at = NULL WHERE id = ANY(:ids) AND hotel_id = :h"), {"ids": [r["id"] for r in rows], "h": hotel})


@router.post("/website/booking/find", status_code=204)
def find_booking(body: FindIn, after: BackgroundTasks) -> None:
    """Public. Always the same answer, and the work is done after it: nobody learns here who stays at the hotel."""
    if not os.environ.get("HK_SMTP_HOST"):
        raise fail(503, "MAIL_OFF", "The hotel cannot send emails now. Please contact the front desk.")
    with engine().begin() as c:
        hotel = site_hotel(c)
    after.add_task(send_links, hotel, body.email)


@router.post("/website/booking/cancel")
def cancel_booking(body: TokenIn) -> Booking:
    """Public. Frees the rooms, and opens the request again so the front desk sees it even after Done."""
    with engine().begin() as c:
        r, b = my_booking(c, body.token, "FOR UPDATE OF w")
        if b.status == "cancelled":
            return b  # a second tap changes nothing
        if not b.can_cancel:
            raise fail(409, "TOO_LATE", "It is too late to cancel online. Please contact the front desk.")
        c.execute(text("UPDATE website_requests SET cancelled_at = now(), status = 'open', done_at = NULL, updated_at = now(), "
                       "updated_by = 'website' WHERE id = :i AND hotel_id = :h"), {"i": r["id"], "h": r["hotel_id"]})  # fmt: skip
        trace(c, r, "website_booking_cancelled", {"status": "open", "cancelled": True})
        return my_booking(c, body.token)[1]


@router.get("/website/requests")
def open_requests(booked: bool = False, past: bool = False, me: Me = Depends(desk)) -> list[WebsiteRequest]:
    """What the front desk still has to answer, oldest first. booked: the stays already answered that still hold a room.
    past: the guests who checked out in the last 30 days, newest first."""
    which = ("w.status = 'done' AND w.checked_out_at > now() - interval '30 days' ORDER BY w.checked_out_at DESC, w.id" if past
             else "w.status = 'done' AND w.room_ids IS NOT NULL AND w.cancelled_at IS NULL AND w.checked_out_at IS NULL AND w.leave >= "
             "(SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h) ORDER BY w.arrive, w.id" if booked
             else "w.status = 'open' ORDER BY w.created_at, w.id")  # fmt: skip
    with hotel_tx(me.hotel_id) as c:
        return [WebsiteRequest(**r) for r in c.execute(
            text(f"SELECT id, created_at, {', '.join(FIELDS)}, mail, 'BK-' || booking_no AS booking_number, total, currency, cancelled_at, checked_in_at, checked_out_at, {DUE_IN} AS due_in, "
                 f"(SELECT array_agg(r.number ORDER BY r.number) FROM rooms r WHERE r.hotel_id = w.hotel_id AND r.id = ANY(w.room_ids) AND NOT {READY}) AS not_ready, "
                 "(SELECT array_agg(r.number ORDER BY r.number) FROM rooms r "
                 "WHERE r.hotel_id = w.hotel_id AND r.id = ANY(w.room_ids)) AS room_numbers FROM website_requests w "
                 f"WHERE w.hotel_id = :h AND {which}"), {"h": me.hotel_id}).mappings()]  # fmt: skip


# The same rule as isReady in ui.tsx: agent #4 said Ready, or nothing is left to do in an inspected room.
READY = ("(coalesce((SELECT t.status = 'ready' FROM tasks t WHERE t.hotel_id = r.hotel_id AND t.room_id = r.id ORDER BY t.id DESC LIMIT 1), "
         "r.condition = 'inspected'))")


def desk_row(c, me: Me, request_id: uuid.UUID):
    r = c.execute(text("SELECT id, hotel_id, kind, status, done_at, updated_by, cancelled_at, room_ids, checked_in_at, "
                       f"{DUE_IN} AS due_in FROM website_requests w WHERE id = :i AND hotel_id = :h FOR UPDATE"), {"i": request_id, "h": me.hotel_id}).mappings().first()  # fmt: skip
    if not r:
        raise fail(404, "NOT_FOUND", "There is no such request.")
    return r


class DoneIn(BaseModel):
    cancelled: bool = False  # what the card on the screen showed


@router.post("/website/requests/{request_id}/done", status_code=204)
def done(request_id: uuid.UUID, body: DoneIn = DoneIn(), me: Me = Depends(desk)) -> None:
    with hotel_tx(me.hotel_id) as c:
        r = desk_row(c, me, request_id)
        # The guest cancelled after this screen loaded: Done on the old card must not hide that.
        if r["status"] != "open" or bool(r["cancelled_at"]) != body.cancelled:
            raise fail(409, "WRONG_STATE", "This request has changed. Look at the list again.")
        c.execute(text("UPDATE website_requests SET status = 'done', done_at = now(), updated_at = now(), updated_by = :u "
                       "WHERE id = :i AND hotel_id = :h"), {"i": request_id, "h": me.hotel_id, "u": str(me.user_id)})  # fmt: skip
        trace(c, r, "website_request_done", {"status": "done"}, me)


# A checkout was just taken back and the worker has not put the guest back yet: the newest of the two events says who is right.
COMING_BACK = ("coalesce((SELECT e.event_name = 'checkout_undone' FROM events_outbox e WHERE e.hotel_id = r.hotel_id AND e.payload->>'room_id' = r.id::text "
               "AND e.event_name IN ('pms.checkout', 'checkout_undone') ORDER BY e.id DESC LIMIT 1), false)")


@router.post("/website/requests/{request_id}/checkin", status_code=204)
def check_in(request_id: uuid.UUID, me: Me = Depends(desk)) -> None:
    """The guest is here: every room of the booking becomes Occupied, or none. The Orchestrator changes the rooms, as for a checkout.
    A room that is not cleaned yet is not refused: the screen says so first, and the front desk decides."""
    with hotel_tx(me.hotel_id) as c:
        r = desk_row(c, me, request_id)
        if not r["due_in"]:
            raise fail(409, "WRONG_STATE", "This booking has changed, or it is not for today.")
        rooms = c.execute(text(f"SELECT r.id, r.occupancy, {OUT} AS closed, {COMING_BACK} AS coming_back "
                               "FROM rooms r WHERE r.hotel_id = :h AND r.id = ANY(:ids) ORDER BY r.id FOR UPDATE"),
                          {"h": me.hotel_id, "ids": r["room_ids"]}).all()  # fmt: skip
        if any(x.closed for x in rooms):
            raise fail(409, "ROOM_CLOSED", "A room of this booking is out of service.")
        if any(x.occupancy in ("occupied", "due_out") or x.coming_back for x in rooms):
            raise fail(409, "ROOM_NOT_EMPTY", "The guest before is still in the room.")
        c.execute(text("UPDATE website_requests SET checked_in_at = now(), updated_at = now(), updated_by = :u "
                       "WHERE id = :i AND hotel_id = :h"), {"i": request_id, "h": me.hotel_id, "u": str(me.user_id)})  # fmt: skip
        trace(c, r, "website_booking_checked_in", {"checked_in": True}, me)
        for x in rooms:
            add_event(c, me.hotel_id, "pms.checkin", f"checkin:{request_id}:{x.id}", {"room_id": x.id}, by=str(me.user_id))


@router.post("/website/requests/{request_id}/cancel", status_code=204)
def desk_cancel(request_id: uuid.UUID, me: Me = Depends(desk)) -> None:
    """The guest asked the front desk, also when it is too late to cancel online. Frees the rooms; no fee is worked out here."""
    with hotel_tx(me.hotel_id) as c:
        r = desk_row(c, me, request_id)
        if not r["room_ids"] or r["cancelled_at"] or r["checked_in_at"]:  # a guest who is here checks out
            raise fail(409, "WRONG_STATE", "This booking holds no room, or the guest is already here.")
        c.execute(text("UPDATE website_requests SET cancelled_at = now(), status = 'done', done_at = now(), updated_at = now(), updated_by = :u "
                       "WHERE id = :i AND hotel_id = :h"), {"i": request_id, "h": me.hotel_id, "u": str(me.user_id)})  # fmt: skip
        trace(c, r, "website_booking_cancelled", {"status": "done", "cancelled": True}, me)
