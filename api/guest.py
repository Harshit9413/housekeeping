"""Guest requests by QR code. Code only, no AI.

A QR sticker in each room opens /guest/#<token> (no login). The guest picks towels, pillows, a blanket, toiletries
or "something broken". An amenity becomes a guest_requests row given straight to a cleaner: the cleaner who holds the
room's open task, else the freest cleaner on shift (agent #1's query), else nobody (the supervisor's list shows it).
"Something broken" needs the guest's own words and becomes a repair (item 'other', does not block the room) with the usual
repair_requested event; the words stay in repairs.details, not in the event.
So a guest's requests are in two tables: open_asks() reads both, for the list on the page and for "already asked".
The token travels in the POST body, never in the URL, so it is not in request logs or the Referer header.
Requests are taken only while a guest is in the room. Checkout cancels open requests, and an open repair is no longer
the guest's: the next guest never sees it (worker/orchestrator.py).
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import text

from api.auth import Me, fail, hotel_of, open_hotel, require
from api.repairs import GUEST_OPEN, STATUS, request_repair
from api.website import contact_of, words
from db import engine, hotel_tx, set_hotel
from db.events import add_event
from db.models import GUEST_AMENITIES
from worker.agents.a01_assignment import FREEST, ON_SHIFT

router = APIRouter(prefix="/api/v1")
GUEST_ITEMS = (*GUEST_AMENITIES, "something_broken")
PER_HOUR = 10  # requests per room per hour
LATE = "interval '30 minutes'"  # the guest page says "usually within 30 minutes"
# Agent #1's FREEST, but any on-shift cleaner (a towel run costs no credits, so a full day still has someone) and
# open guest requests counted first: with no room tasks every cleaner ties at 0 and the tie went to the same cleaner.
FREEST_FOR_GUEST = text(FREEST.text.replace("WHERE n < lim ORDER BY n, id", "ORDER BY (SELECT count(*) FROM guest_requests g "
                                            "WHERE g.hotel_id = :h AND g.staff_id = x.id AND g.status = 'open'), n, id"))
assert FREEST_FOR_GUEST.text != FREEST.text, "agent #1's FREEST changed: fix FREEST_FOR_GUEST"
CLEANER = f"s.staff_kind = 'cleaner' AND {ON_SHIFT}"  # never a maintenance or desk person who holds a room task
TODAY = "(SELECT (now() AT TIME ZONE h.time_zone)::date FROM hotels h WHERE h.id = rooms.hotel_id)"
GREEN_DAYS = 2  # at most 2 green days in a row; the 3rd day the room is cleaned (long-stay hotels clean every few days)
Token = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class TokenIn(BaseModel):
    token: Token


class GuestRequestIn(TokenIn):
    item: Literal[GUEST_ITEMS]
    qty: int = Field(1, ge=1, le=3, strict=True)  # strict: "2" and true are not 2
    details: words(300) | None = None  # what is broken, in the guest's own words; the other items need none

    @model_validator(mode="after")
    def broken_needs_details(self):
        if self.item == "something_broken" and self.details is None:
            raise ValueError("say what is broken")
        return self


def guest_room(c, token: str, lock: str = ""):
    """The room of a QR token, with the hotel wall set to its hotel. Unknown token: 404, the same for every hotel."""
    set_hotel(c, hotel_of(c, "guest_token", token))  # no hotel: the wall shows no rows, so the room below is None
    r = c.execute(text("SELECT id, hotel_id, number, version, occupancy IN ('occupied', 'due_out') AS accepting, "
                       f"occupancy = 'occupied' AS stayover, {TODAY} AS today, coalesce(green_on = {TODAY}, false) AS green_today "
                       f"FROM rooms WHERE guest_token = :t {lock}"), {"t": token}).first()  # fmt: skip
    if not r:
        raise fail(404, "NOT_FOUND", "This QR code is not valid. Please call the front desk.")
    return r


def open_asks(c, r) -> list[dict]:
    """Everything this guest asked for that is still open. The only place that says what "open" means: a guest sees exactly
    what stops them from asking again. Never an earlier guest's: checkout closes requests and lets go of repairs."""
    h = {"h": r.hotel_id, "r": r.id}
    rows = c.execute(text("SELECT g.item, g.qty FROM guest_requests g "
                          "WHERE g.hotel_id = :h AND g.room_id = :r AND g.status = 'open' ORDER BY g.created_at"), h).mappings()  # fmt: skip
    repairs = c.execute(text(f"SELECT 'something_broken' AS item, {STATUS}, p.details FROM repairs p "
                             f"WHERE p.hotel_id = :h AND p.room_id = :r AND {GUEST_OPEN} ORDER BY p.created_at, p.id"), h).mappings()  # fmt: skip
    return [dict(x) for x in (*rows, *repairs)]


def room_view(c, r) -> dict:
    """Public: never a staff name and nothing about the staff pages, also while the names screen is on (HK_NO_LOGIN)."""
    return {"room_number": r.number, "accepting": r.accepting, "open": open_asks(c, r),
            "stayover": r.stayover, "green_today": r.green_today, "phone": contact_of(c, r.hotel_id).phone}


@router.get("/guest/rooms")
def guest_rooms() -> list[dict]:
    """No-login demo: the rooms with a guest, to open a guest page without the QR code. Empty = logins are on."""
    with engine().begin() as c:
        hotel = open_hotel(c)
        if not hotel:
            return []
        set_hotel(c, hotel)
        return [dict(x) for x in c.execute(text("SELECT number, guest_token AS token FROM rooms WHERE hotel_id = :h "
                "AND occupancy IN ('occupied', 'due_out') ORDER BY number"), {"h": hotel}).mappings()]  # fmt: skip


@router.post("/guest/room")
def guest_room_info(body: TokenIn) -> dict:
    """Public. The room number, whether requests are taken now, this room's open requests and the hotel's phone. No guest data."""
    with engine().begin() as c:
        return room_view(c, guest_room(c, body.token))


@router.post("/guest/requests", status_code=201)
def guest_request(body: GuestRequestIn) -> dict:
    """Public. One request; the answer is the room view again, so the page shows it at once."""
    with engine().begin() as c:
        r = guest_room(c, body.token, "FOR UPDATE")  # the lock makes the count below safe when two taps arrive together
        if not r.accepting:
            raise fail(409, "NO_GUEST", "Requests are taken only while a guest is in the room. Please call the front desk.")
        h = {"h": r.hotel_id, "r": r.id}
        # ponytail: a per-room limit counted in the DB, no IP limiter; the token cannot be guessed (122 random bits).
        # Add an IP limiter if a token ever leaks widely.
        lately = "WHERE hotel_id = :h AND room_id = :r AND created_at > now() - interval '1 hour'"
        n = c.execute(text(f"SELECT (SELECT count(*) FROM guest_requests {lately}) + (SELECT count(*) FROM repairs {lately} AND created_by = 'guest')"), h).scalar()
        if n >= PER_HOUR:
            raise fail(429, "TOO_MANY", "Too many requests from this room. Please call the front desk.")
        broken = body.item == "something_broken"
        if broken:  # several different problems may be open, the same words only once
            if not request_repair(c, r.hotel_id, r.id, "other", False, by="guest", details=body.details, guest_now=True):
                raise fail(409, "ALREADY_REPORTED", "This is already reported.")
            return room_view(c, r)
        if any(x["item"] == body.item for x in open_asks(c, r)):
            raise fail(409, "ALREADY_ASKED", "This is already asked for.")
        # The room's cleaner, else whoever already carries this room's requests (one trip), else the freest.
        staff_id = (c.execute(text("SELECT s.id FROM tasks t JOIN staff s ON s.hotel_id = t.hotel_id AND s.id = t.staff_id "
                                   f"WHERE t.hotel_id = :h AND t.room_id = :r AND t.status <> 'ready' AND {CLEANER}"), h).scalar()
                    or c.execute(text("SELECT s.id FROM guest_requests g JOIN staff s ON s.hotel_id = g.hotel_id AND s.id = g.staff_id "
                                      f"WHERE g.hotel_id = :h AND g.room_id = :r AND g.status = 'open' AND {CLEANER} LIMIT 1"), h).scalar()
                    or c.execute(FREEST_FOR_GUEST, h).scalar())  # fmt: skip
        c.execute(text("INSERT INTO guest_requests (hotel_id, room_id, item, qty, staff_id, created_by, updated_by) "
                       "VALUES (:h, :r, :i, :q, :s, 'guest', 'guest')"), h | {"i": body.item, "q": body.qty, "s": staff_id})  # fmt: skip
        return room_view(c, r)


class GreenIn(TokenIn):
    on: bool = Field(strict=True)


@router.post("/guest/green")
def guest_green(body: GreenIn) -> dict:
    """Public. Green option: a stay-over guest skips cleaning today (on) or asks for it after all (off).
    Event green_option_set: the Orchestrator sets rooms.green_on, agent #1 holds or gives back the task."""
    with engine().begin() as c:
        r = guest_room(c, body.token, "FOR UPDATE")
        if not r.stayover:
            raise fail(409, "NOT_STAYOVER", "Only for a guest who stays tonight. Please call the front desk.")
        if r.green_today == body.on:
            raise fail(409, "ALREADY_ASKED", "This is already asked for.")
        h = {"h": r.hotel_id, "r": str(r.id), "d": r.today}
        n = c.execute(text("SELECT count(*) FROM events_outbox WHERE hotel_id = :h AND event_name = 'green_option_set' "
                           "AND payload->>'room_id' = :r AND created_at > now() - interval '1 hour'"), h).scalar()  # fmt: skip
        if n >= PER_HOUR:
            raise fail(429, "TOO_MANY", "Too many requests from this room. Please call the front desk.")
        if body.on and c.execute(text("SELECT 1 FROM tasks WHERE hotel_id = :h AND room_id = CAST(:r AS uuid) "
                                      "AND status = 'cleaning'"), h).first():  # fmt: skip
            raise fail(409, "CLEANING_STARTED", "Our cleaner is already in your room.")
        # ponytail: an undo does not reset the count (simple rule); count the applied days if guests complain.
        if body.on and c.execute(text("SELECT count(DISTINCT payload->>'day') FROM events_outbox WHERE hotel_id = :h "
                                      "AND event_name = 'green_option_set' AND payload->>'room_id' = :r AND (payload->>'on')::boolean "
                                      "AND CAST(payload->>'day' AS date) BETWEEN CAST(:d AS date) - :n AND CAST(:d AS date) - 1"),
                                 h | {"n": GREEN_DAYS}).scalar() >= GREEN_DAYS:  # fmt: skip
            raise fail(409, "CLEAN_DUE", "Your room is cleaned today: it was skipped the last 2 days.")
        if not add_event(c, r.hotel_id, "green_option_set", f"green:{r.id}:{body.on}:{r.version}",
                         {"room_id": r.id, "on": body.on, "day": r.today.isoformat()}, by="guest"):  # fmt: skip
            raise fail(409, "TRY_AGAIN", "This change is already on its way.")
        return room_view(c, r) | {"green_today": body.on}  # the worker sets the room in a few seconds


LIST = ("SELECT g.id, r.number, g.item, g.qty, s.display_name AS cleaner, g.created_at, "
        "floor(extract(epoch FROM now() - g.created_at) / 60)::int AS minutes, "
        f"now() - g.created_at > {LATE} AS late FROM guest_requests g "
        "JOIN rooms r ON r.hotel_id = g.hotel_id AND r.id = g.room_id "
        "LEFT JOIN staff s ON s.hotel_id = g.hotel_id AND s.id = g.staff_id WHERE g.status = 'open' ")  # fmt: skip


@router.get("/guest-requests/mine")
def my_guest_requests(me: Me = Depends(require("staff"))) -> list[dict]:
    """The cleaner's open guest requests, oldest first."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(x) for x in c.execute(text(LIST + "AND s.user_id = :u ORDER BY g.created_at"), {"u": me.user_id}).mappings()]


@router.get("/guest-requests")
def guest_requests(me: Me = Depends(require("manager", "supervisor", "front_desk"))) -> list[dict]:
    """Every open guest request, oldest first; late after 30 minutes. The front desk never sees who holds it."""
    with hotel_tx(me.hotel_id) as c:
        rows = [dict(x) | {"assigned": x["cleaner"] is not None} for x in c.execute(text(LIST + "ORDER BY g.created_at")).mappings()]
    if me.role == "front_desk":
        for x in rows:
            x["cleaner"] = None
    return rows


@router.post("/guest-requests/{request_id}/done", status_code=204)
def guest_request_done(request_id: uuid.UUID, me: Me = Depends(require("staff", "manager", "supervisor", "front_desk"))) -> None:
    """A cleaner closes only their own request (else 404, like MINE); the desk, supervisor and manager close any."""
    mine = "JOIN staff s ON s.hotel_id = g.hotel_id AND s.id = g.staff_id AND s.user_id = :u " if me.role == "staff" else ""
    with hotel_tx(me.hotel_id) as c:
        g = c.execute(text(f"SELECT g.status FROM guest_requests g {mine}WHERE g.id = :g FOR UPDATE OF g"),
                      {"g": request_id, "u": me.user_id}).first()  # fmt: skip
        if g is None:
            raise fail(404, "NOT_FOUND", "Request not found.")
        if g.status != "open":
            raise fail(409, "WRONG_STATE", "This request is already closed.")
        c.execute(text("UPDATE guest_requests SET status = 'done', done_at = now(), updated_at = now(), updated_by = :u "
                       "WHERE id = :g AND hotel_id = :h"), {"g": request_id, "u": str(me.user_id), "h": me.hotel_id})  # fmt: skip
