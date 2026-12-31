"""Hotel website requests on real PostgreSQL: the public form, the front desk list, Done, roles, hotel walls. Fake data only."""

import json
import re
import smtplib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from api import auth, website
from api.mails import letter
from db.models import REPAIR_ITEMS
from tests.conftest import owner
from tests.test_auth import add, client, email, hotel, login  # noqa: F401 (fixture)
from tests.test_tasks_api import API, cleaner, h, other_hotel  # noqa: F401 (fixture)

URL = f"{API}/website/requests"
DAY = date.today() + timedelta(days=30)
GUEST = {"name": "Fake Guest", "email": "guest@example.test"}
ROOM = GUEST | {"kind": "room", "room_type": "deluxe", "arrive": str(DAY), "leave": str(DAY + timedelta(days=2)),
                "rooms": 1, "adults": 2, "children": 0}  # fmt: skip
MESSAGE = GUEST | {"kind": "message", "message": "Do you have parking?"}


@pytest.fixture
def site(h, monkeypatch):  # noqa: F811
    """The website belongs to the first hotel, so make this test's hotel the first one. Tests book the same stay again and again."""
    monkeypatch.setattr(website, "REPEAT_SECONDS", 0)
    with owner().begin() as c:
        c.execute(text("UPDATE hotels SET created_at = (SELECT min(created_at) FROM hotels) - interval '1 day' WHERE id = :h"), {"h": h["id"]})
    return h


def test_room_and_message_reach_the_front_desk(site):
    assert client().post(URL, json=ROOM).status_code == 200
    assert client().post(URL, json=MESSAGE).status_code == 200
    desk = login(site["front_desk"])
    room, message = desk.get(URL).json()
    assert {k: room[k] for k in ROOM} == ROOM and room["message"] is None
    assert {k: message[k] for k in MESSAGE} == MESSAGE and message["arrive"] is None
    assert len(login(site["manager"]).get(URL).json()) == 2
    assert desk.post(f"{URL}/{room['id']}/done").status_code == 204
    assert desk.post(f"{URL}/{room['id']}/done").status_code == 409
    assert [r["id"] for r in desk.get(URL).json()] == [message["id"]]


def test_roles_and_hotel_walls(site):
    client().post(URL, json=MESSAGE)
    rid = login(site["front_desk"]).get(URL).json()[0]["id"]
    for who, code in ((client(), 401), (cleaner(site), 403), (login(site["supervisor"]), 403)):
        assert who.get(URL).status_code == code
        assert who.post(f"{URL}/{rid}/done").status_code == code
    stranger = login(other_hotel()["manager"])
    assert stranger.get(URL).json() == []
    assert stranger.post(f"{URL}/{rid}/done").status_code == 404


@pytest.mark.parametrize("bad", [
    ROOM | {"name": "  "}, ROOM | {"name": "x" * 81}, ROOM | {"email": "secret-typo"}, ROOM | {"room_type": "castle"},
    ROOM | {"arrive": "2020-01-01"}, ROOM | {"leave": ROOM["arrive"]}, ROOM | {"rooms": 0}, ROOM | {"adults": 10},
    MESSAGE | {"message": ""}, MESSAGE | {"message": "x" * 1001}, MESSAGE | {"message": "a\x00b"},
    ROOM | {"email": "a@b.test,c@d.test"}, ROOM | {"email": "a..b@example.test"}, ROOM | {"email": "<a@b.test>"},
    ROOM | {"leave": str(DAY + timedelta(days=31))},
    ROOM | {"arrive": str(date.today() + timedelta(days=367)), "leave": str(date.today() + timedelta(days=368))}, GUEST | {"kind": "other"}, {},
])  # fmt: skip
def test_bad_input_is_refused_and_not_repeated(site, bad):
    r = client().post(URL, json=bad)
    assert r.status_code == 400 and "secret-typo" not in r.text and "Fake Guest" not in r.text
    assert login(site["front_desk"]).get(URL).json() == []


def test_two_guests_per_room_children_included(site):
    rooms_of(site, ("901", {}), ("902", {}))
    for n in ({"adults": 9, "children": 9}, {"adults": 3}, {"children": 1}, {"rooms": 2, "adults": 4, "children": 1}, {"room_type": None, "adults": 3}):
        r = client().post(URL, json=ROOM | n)
        assert (r.status_code, r.json()["code"]) == (400, "TOO_MANY_GUESTS")
    assert login(site["front_desk"]).get(URL).json() == []
    assert book(rooms=2, adults=3, children=1) == ["901", "902"]


@pytest.mark.parametrize("rooms, adults, children, code", [
    (3, 1, 0, None), (9, 1, 0, None), (3, 1, 2, None), (3, 2, 1, None),  # one adult may book several rooms
    (1, 1, 0, None), (1, 1, 1, None), (3, 3, 0, None), (3, 3, 3, None), (2, 4, 0, None),
    (1, 2, 1, "TOO_MANY_GUESTS"), (1, 9, 9, "TOO_MANY_GUESTS"),
    (1, 0, 0, "BAD_INPUT"), (3, 0, 0, "BAD_INPUT"), (1, 0, 1, "BAD_INPUT"),  # but at least one adult
    (10, 1, 0, "BAD_INPUT"),
])  # fmt: skip
def test_guests_and_rooms(site, rooms, adults, children, code):
    rooms_of(site, *((str(n), {}) for n in range(901, 910)))
    one = free(rooms=1).json()["totals"]["deluxe"]
    r = client().post(URL, json=ROOM | {"rooms": rooms, "adults": adults, "children": children})
    if code:
        assert (r.status_code, r.json()["code"]) == (400, code)
        assert login(site["front_desk"]).get(URL).json() == []  # nothing was saved
    else:
        assert r.status_code == 200 and len(r.json()["rooms"]) == rooms
        assert r.json()["total"] == rooms * one  # every room is paid for


def test_nine_rooms_for_one_adult_only_when_nine_are_free(site):
    rooms_of(site, *((str(n), {}) for n in range(901, 909)))  # 8
    assert "deluxe" not in free(rooms=9).json()["totals"]
    assert book(rooms=9, adults=1) == []


def test_a_second_booking_for_the_same_dates_asks_first(site):
    rooms_of(site, *((str(n), {}) for n in range(901, 909)))
    say = {"code": "ALREADY_BOOKED", "message": "You already have a booking for these dates. Do you want to book another room?"}

    def asked(**change):
        """Refused with exactly this answer (no name, room or code of the first booking), and nothing is saved."""
        r = client().post(URL, json=ROOM | change)
        got = r.json()
        return r.status_code == 409 and {k: got[k] for k in say} == say and set(got) <= {*say, "details", "request_id"} and not got.get("details") and saved() == n

    def saved():
        with owner().begin() as c:
            return c.execute(text("SELECT count(*) FROM website_requests WHERE hotel_id = :h"), {"h": site["id"]}).scalar()

    token = client().post(URL, json=ROOM).json()["token"]
    n = saved()
    assert n == 1
    assert asked() and asked(another=False)
    assert asked(email=f"  {GUEST['email'].upper()} ")
    assert asked(name="Other Name", adults=1, extras=["pickup"]) and asked(rooms=2)  # the same stay, whatever else changed
    assert asked(room_type=None)  # any room: every type counts
    with owner().begin() as c:  # long ago is still the same booking
        c.execute(text("UPDATE website_requests SET created_at = now() - interval '9 days' WHERE hotel_id = :h"), {"h": site["id"]})
    assert asked()
    assert client().post(URL, json=ROOM | {"another": "yes"}).status_code == 400

    assert client().post(URL, json=ROOM | {"another": True}).json()["rooms"] == ["902"]  # "Yes, book another"
    n = saved()
    assert n == 2 and asked()
    # Other dates, another email or another type: no question.
    for other in ({"leave": str(DAY + timedelta(days=3))}, {"arrive": str(DAY + timedelta(days=1))}, {"email": "other@example.test"}):
        assert client().post(URL, json=ROOM | other).status_code == 200
    assert client().post(URL, json=ROOM | {"room_type": "standard"}).status_code == 200
    # Cancelled bookings do not count, but one that is left does.
    second = client().post(URL, json=ROOM | {"email": "third@example.test"}).json()["token"]
    n = saved()
    assert asked(email="third@example.test")
    for t in (token, second):
        assert client().post(f"{API}/website/booking/cancel", json={"token": t}).status_code == 200
    assert asked()
    assert client().post(URL, json=ROOM | {"email": "third@example.test"}).status_code == 200


def test_an_any_room_booking_counts_for_every_type(site):
    rooms_of(site, ("901", {}), ("902", {}))
    assert client().post(URL, json=ROOM | {"room_type": None}).json()["rooms"] == ["101"]  # the cheapest type
    for kind in (None, "deluxe", "standard"):
        assert client().post(URL, json=ROOM | {"room_type": kind}).json()["code"] == "ALREADY_BOOKED"


def test_two_bookings_at_the_same_moment_make_one(site):
    rooms_of(site, *((str(n), {}) for n in range(901, 907)))
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: client().post(URL, json=ROOM), range(4)))
    assert sorted(r.status_code for r in got) == [200, 409, 409, 409]
    assert {r.json()["code"] for r in got if r.status_code == 409} == {"ALREADY_BOOKED"}
    assert len(login(site["front_desk"]).get(URL).json()) == 1


def test_the_same_request_without_a_room_sent_again_is_refused(site, monkeypatch):
    monkeypatch.setattr(website, "REPEAT_SECONDS", 120)
    with ThreadPoolExecutor(4) as pool:  # no room is free: nothing is booked, and the front desk gets it once
        got = list(pool.map(lambda _: client().post(URL, json=ROOM), range(4)))
    assert sorted(r.status_code for r in got) == [200, 409, 409, 409]
    assert {r.json()["code"] for r in got if r.status_code == 409} == {"ALREADY_SENT"}
    assert len(login(site["front_desk"]).get(URL).json()) == 1
    rooms_of(site, ("901", {}))
    monkeypatch.setattr(website, "REPEAT_SECONDS", 0)
    assert client().post(URL, json=ROOM).json()["rooms"] == ["901"]  # a room is free now: it is their first booking


def test_prices_give_the_hotels_own_date(site):
    for zone in ("Pacific/Kiritimati", "Pacific/Pago_Pago"):  # never the same date
        with owner().begin() as c:
            c.execute(text("UPDATE hotels SET time_zone = :z WHERE id = :h"), {"z": zone, "h": site["id"]})
        assert client().get(f"{API}/website/prices").json()["today"] == str(datetime.now(ZoneInfo(zone)).date())


def test_too_many_in_one_hour(site, monkeypatch):
    monkeypatch.setattr(website, "PER_HOUR", 2)
    assert [client().post(URL, json=MESSAGE).status_code for _ in range(3)] == [200, 200, 429]


def test_no_login_mode_uses_the_open_hotel(h, monkeypatch):  # noqa: F811
    monkeypatch.setattr(auth, "NO_LOGIN", email(h["manager"]))
    assert client().post(URL, json=MESSAGE).status_code == 200
    assert len(login(h["front_desk"]).get(URL).json()) == 1


@pytest.mark.parametrize("cols", [
    {"kind": "message"}, {"kind": "room", "message": "Do you have parking?"}, {"kind": "message", "message": "Do you have parking?", "rooms": 1},
    {"kind": "message", "message": "Do you have parking?", "status": "done"}, {"kind": "message", "message": "Do you have parking?", "booking_no": 1001},
    {"kind": "message", "message": "Do you have parking?", "topic": "castle"},
    {"kind": "room", "arrive": DAY, "leave": DAY + timedelta(days=1), "rooms": 1, "adults": 1, "children": 0, "topic": "spa"},
    {"kind": "room", "arrive": DAY, "leave": DAY, "rooms": 1, "adults": 1, "children": 0},
    {"kind": "room", "arrive": DAY, "leave": DAY + timedelta(days=1), "rooms": 0, "adults": 1, "children": 0},
])  # fmt: skip
def test_the_database_refuses_half_filled_rows(h, cols):  # noqa: F811
    with pytest.raises(IntegrityError), owner().begin() as c:
        add(c, "website_requests", hotel_id=h["id"], **GUEST, **cols)


def rooms_of(site, *rows):
    """Only these deluxe rooms: (number, extra columns)."""
    with owner().begin() as c:
        for number, cols in rows:
            add(c, "rooms", hotel_id=site["id"], number=number, floor=9, room_type="deluxe", **cols)


def book(**change):
    """Books, and answers "Yes, book another" when there is one already: these tests book the same stay again and again."""
    r = client().post(URL, json=ROOM | {"another": True} | change)
    assert r.status_code == 200
    return r.json()["rooms"]


def test_booking_picks_a_free_room_and_never_twice(site):
    rooms_of(site, ("901", {"occupancy": "occupied"}), ("902", {"occupancy": "vacant"}), ("903", {"condition": "out_of_order"}),
             ("904", {"condition": "out_of_service"}))  # fmt: skip
    assert book(rooms=3, adults=3) == []  # too few: none at all, and nothing is held
    assert book() == ["902"]  # the empty room first
    assert book() == ["901"]
    assert book() == []
    assert book(arrive=ROOM["leave"], leave=str(DAY + timedelta(days=3))) == ["902"]  # the day one guest leaves, the next can come
    assert book(arrive=str(DAY - timedelta(days=1)), leave=ROOM["arrive"], rooms=2) == ["902", "901"]
    seen = login(site["front_desk"]).get(URL).json()
    assert [r["room_numbers"] for r in seen] == [None, ["902"], ["901"], None, ["902"], ["901", "902"]]
    assert {r["mail"] for r in seen} == {None}


def free(**change):
    stay = {k: ROOM[k] for k in ("arrive", "leave", "rooms")} | change
    return client().get(f"{API}/website/free", params=stay)


def kinds(**change):
    return list(free(**change).json()["totals"])


def test_search_says_what_is_free_and_holds_nothing(site):
    assert kinds() == ["standard", "any"]  # rooms 101 and 102
    rooms_of(site, ("901", {}))
    assert kinds() == kinds() == ["standard", "deluxe", "any"]
    assert kinds(rooms=2) == ["standard", "any"]
    assert kinds(rooms=3) == ["any"]  # only as a mix
    assert kinds(rooms=4) == []
    assert login(site["front_desk"]).get(URL).json() == []
    assert book() == ["901"]
    assert kinds() == ["standard", "any"]
    assert kinds(arrive=ROOM["leave"], leave=str(DAY + timedelta(days=3))) == ["standard", "deluxe", "any"]


@pytest.mark.parametrize("bad", [
    {"arrive": "2020-01-01"}, {"leave": ROOM["arrive"]}, {"leave": str(DAY + timedelta(days=31))}, {"rooms": 0}, {"rooms": 10}, {"arrive": "x"},
    {"arrive": str(date.today() + timedelta(days=367)), "leave": str(date.today() + timedelta(days=368))},
])  # fmt: skip
def test_search_refuses_bad_dates_and_counts(site, bad):
    assert free(**bad).status_code == 400


def test_a_done_booking_still_holds_its_room(site):
    rooms_of(site, ("901", {}))
    assert book() == ["901"]
    desk = login(site["front_desk"])
    desk.post(f"{URL}/{desk.get(URL).json()[0]['id']}/done")
    assert book() == []


def test_a_room_with_a_big_open_repair_is_not_booked(site):
    rooms_of(site, ("901", {}))
    with owner().begin() as c:
        room = c.execute(text("SELECT id FROM rooms WHERE hotel_id = :h AND number = '901'"), {"h": site["id"]}).scalar_one()
        add(c, "repairs", hotel_id=site["id"], room_id=room, item=REPAIR_ITEMS[0], blocks_room=True)
    assert book() == []
    with owner().begin() as c:
        c.execute(text("UPDATE repairs SET fixed_at = now() WHERE room_id = :r"), {"r": room})
    assert book() == ["901"]


def test_today_only_empty_rooms_and_never_a_room_waiting_for_a_guest(site):
    with owner().begin() as c:
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": site["id"]}).scalar()
    rooms_of(site, ("901", {"occupancy": "occupied"}), ("902", {"occupancy": "due_out"}))
    assert book(arrive=str(today), leave=str(today + timedelta(days=1))) == []
    rooms_of(site, ("903", {}), ("904", {"arrival_at": datetime.now(timezone.utc)}))
    assert book(arrive=str(today), leave=str(today + timedelta(days=1)), rooms=2) == []
    assert book(arrive=str(today), leave=str(today + timedelta(days=1))) == ["903"]


class FakeSMTP:
    out: list = []
    broken = False

    def __init__(self, host, port, timeout):
        assert (host, port, timeout) == ("mail.test", 2525, 10)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def send_message(self, msg, to_addrs):
        if self.broken:
            raise smtplib.SMTPRecipientsRefused({GUEST["email"]: (550, b"no")})
        self.out.append((msg, to_addrs))


@pytest.fixture
def outbox(monkeypatch):
    monkeypatch.setenv("HK_SMTP_HOST", "mail.test")
    monkeypatch.setenv("HK_SMTP_PORT", "2525")
    monkeypatch.delenv("HK_SMTP_USER", raising=False)
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(FakeSMTP, "out", [])
    return FakeSMTP.out


def plain(mail):
    return mail.get_body(("plain",)).get_content()


def page(mail):
    return mail.get_body(("html",)).get_content()


def test_booking_mail(site, outbox):
    rooms_of(site, ("901", {}))
    r = client().post(URL, json=ROOM | {"extras": ["pickup"]}).json()
    assert (r["rooms"], r["mail"]) == (["901"], True)
    assert client().post(URL, json=ROOM | {"another": True, "name": "Win at evil.com"}).json()["rooms"] == []
    (booked, to), (none, _) = outbox
    assert to == [GUEST["email"]] and "Dear Fake Guest," in plain(booked) and "Room number: 901" in plain(booked)
    for body in (plain(booked), page(booked)):
        assert f"http://localhost:5173/hotel/booking/#{r['token']}" in body and "See or cancel your booking" in body
        for part in ("BK-1001", "INR 25,500 (sample price", "INR 12,000", "Airport pickup (requested)", "INR 1,500", f"Free cancellation until {website.day(DAY - timedelta(days=2))}."):
            assert part in body
        for empty in ("None", "Phone", "Address", "from 1", "by 1"):  # nothing is filled in, so no line
            assert empty not in body
    assert r["booking_number"] == "BK-1001" and r["can_cancel"] is True
    assert "No room is booked yet" in plain(none) and "BK-1002" in plain(none) and "evil" not in none.as_string()
    assert [r["mail"] for r in login(site["front_desk"]).get(URL).json()] == ["sent", "sent"]


CONTACT = {"phone": "+91 141 555 0100", "address": "1 Test Road", "email": "desk@example.test", "check_in": "14:00", "check_out": "11:00",
           "messages_to": "inbox@example.test"}  # fmt: skip


def set_contact(site, **change):
    ad = login(site["admin"])
    return ad.post(f"{API}/admin/hotel", json=ad.get(f"{API}/admin/hotel").json() | CONTACT | change)


def test_contact_details_come_from_one_setting(site):
    empty = client().get(f"{API}/website/hotel").json()
    assert empty == {"name": empty["name"]} | dict.fromkeys(["phone", "address", "email", "check_in", "check_out"])
    for bad in ({"phone": "call me"}, {"email": "a@b.test,c@d.test"}, {"check_in": "25:00"}, {"address": "a\nb"}, {"messages_to": "x"}):
        assert set_contact(site, **bad).status_code == 400
    assert set_contact(site, name="Test Palace", address="  ").status_code == 200
    seen = client().get(f"{API}/website/hotel").json()
    assert seen == {k: v for k, v in CONTACT.items() if k != "messages_to"} | {"name": "Test Palace", "address": None}  # who gets the messages is not public
    login(site["admin"]).post(ADMIN, json=PRICES)  # the other settings stay
    assert client().get(f"{API}/website/hotel").json() == seen
    with owner().begin() as c:
        c.execute(text("UPDATE hotels SET settings = settings || '{\"contact\": {\"phone\": 5}}' WHERE id = :h"), {"h": site["id"]})
    assert client().get(f"{API}/website/hotel").json()["phone"] is None  # damaged by hand: the site stays up


@pytest.mark.parametrize("topic, what", [(None, "Message"), ("table", "Table booking request"), ("spa", "Spa booking request")])
def test_a_message_sends_one_email_to_the_guest_and_one_to_the_hotel(site, outbox, topic, what):
    set_contact(site, name="Test Palace")
    words = "Friday 7 pm <b>four</b> people"
    assert client().post(URL, json=MESSAGE | {"topic": topic, "message": words}).status_code == 200
    (thanks, guest), (told, inbox) = outbox
    assert (guest, inbox) == ([GUEST["email"]], ["inbox@example.test"])
    assert thanks["From"].addresses[0].display_name == "Test Palace" and thanks["Reply-To"] == "desk@example.test" and told["Reply-To"] == GUEST["email"]
    for body in (plain(thanks), page(thanks)):
        assert "Thank you, we have received your message" in body and what in body and "Friday" not in body
    assert words in plain(told) and "Friday 7 pm &lt;b&gt;four&lt;/b&gt; people" in page(told) and "<b>" not in page(told)
    for part in (what, GUEST["name"], GUEST["email"], "Sent"):
        assert part in plain(told) and part in page(told)
    assert login(site["front_desk"]).get(URL).json()[0]["mail"] == "sent"


def test_a_message_without_a_hotel_address_or_with_broken_mail_is_saved(site, outbox, monkeypatch, capfd):
    assert client().post(URL, json=MESSAGE).status_code == 200  # no address is set
    set_contact(site, messages_to=None)
    assert client().post(URL, json=MESSAGE).status_code == 200
    assert [to for _, to in outbox] == [[GUEST["email"]], [GUEST["email"]], ["desk@example.test"]]
    monkeypatch.setattr(FakeSMTP, "broken", True)
    assert client().post(URL, json=MESSAGE).status_code == 200
    assert [r["mail"] for r in login(site["front_desk"]).get(URL).json()] == ["guest_only", "sent", "failed"]
    out = "".join(capfd.readouterr())
    assert "website_mail_failed" in out and not [w for w in (GUEST["email"], GUEST["name"], MESSAGE["message"]) if w in out]


def test_one_person_sends_three_messages_an_hour(site):
    assert [client().post(URL, json=MESSAGE | {"email": e}).status_code for e in (GUEST["email"], GUEST["email"].upper(), GUEST["email"])] == [200] * 3
    r = client().post(URL, json=MESSAGE)
    assert (r.status_code, r.json()["code"]) == (429, "TOO_MANY_MESSAGES")
    assert client().post(URL, json=MESSAGE | {"email": "other@example.test"}).status_code == 200
    assert client().post(URL, json=ROOM).status_code == 200  # a booking is no message


def test_booking_mail_for_three_rooms_of_two_types(site, outbox):
    rooms_of(site, ("901", {}))
    login(site["admin"]).post(ADMIN, json=PRICES)
    set_contact(site)
    r = client().post(URL, json=ROOM | {"room_type": None, "rooms": 3, "adults": 4, "children": 1}).json()
    login(site["admin"]).post(ADMIN, json=PRICES | {"standard": 999})
    body = plain(outbox[0][0])
    for part in ("Room type: Standard Room x 2\nSuite Deluxe x 1", f"Room number: {', '.join(r['rooms'])}", "Rooms: 3", "Adults: 4", "Children: 1", "Nights: 2",
                 "Price per night: Standard Room: USD 100 per room\nSuite Deluxe: USD 300 per room", "Total: USD 1,000", ", from 2:00 PM", ", by 11:00 AM",
                 "Address: 1 Test Road", "Phone: +91 141 555 0100", "Email: desk@example.test"):  # fmt: skip
        assert part in body, body
    assert "requested" not in body and "sample" not in body
    with owner().begin() as c:
        saved = c.execute(text("SELECT rates FROM website_requests WHERE hotel_id = :h"), {"h": site["id"]}).scalar_one()
    assert saved == {"standard": 100, "deluxe": 300}  # as when booked


@pytest.mark.parametrize("days, can", [(1, False), (10, True)])
def test_cancel_words_only_when_it_is_still_possible(site, outbox, days, can):
    rooms_of(site, ("901", {}))
    set_contact(site)
    today = date.fromisoformat(client().get(f"{API}/website/prices").json()["today"])
    r = client().post(URL, json=ROOM | {"arrive": str(today + timedelta(days=days)), "leave": str(today + timedelta(days=days + 1))}).json()
    assert r["rooms"] == ["901"] and r["can_cancel"] is can
    client().post(f"{MINE}/find", json={"email": GUEST["email"]})
    for mail, _ in outbox:
        assert (">See or cancel your booking</a>" in page(mail), ">See your booking</a>" in page(mail)) == (can, not can)
    late = "Your stay is too close to cancel online. Please contact the front desk: phone +91 141 555 0100 or email desk@example.test."
    assert (late in plain(outbox[0][0]), "Free cancellation until" in plain(outbox[0][0])) == (not can, can)
    assert client().post(f"{MINE}/cancel", json={"token": r["token"]}).status_code == (200 if can else 409)


def test_html_in_a_name_is_shown_as_text():
    hotel = website.Contact(name="A & <i>B</i>")
    text_, html = letter(hotel, "Title", "Dear <b>Test</b>,", ["x"], [("Name", "<b>Test</b>")], (), [("Go", 'http://x/"><script>')])
    assert "<b>Test</b>" in text_ and "&lt;b&gt;Test&lt;/b&gt;" in html and "A &amp; &lt;i&gt;B" in html
    assert not [t for t in ("<b>", "<i>", "<script>") if t in html]


def test_room_names_are_the_websites():
    en = json.loads((Path(__file__).parents[1] / "web/src/locales/en.json").read_text())["hotel"]
    assert website.TYPES == {k: en[k] for k in website.TYPES}


def test_broken_mail_keeps_the_booking_and_logs_no_guest(site, outbox, monkeypatch, capfd):
    monkeypatch.setattr(FakeSMTP, "broken", True)
    rooms_of(site, ("901", {}))
    assert book() == ["901"]
    assert login(site["front_desk"]).get(URL).json()[0]["mail"] == "failed"
    out = "".join(capfd.readouterr())
    assert GUEST["email"] not in out and GUEST["name"] not in out


@pytest.mark.parametrize("name, odd", [
    ("J.R. O'Neil-Smith Jr.", False), ("हर्षित जांगिड़", False), ("José Ángel", False),
    ("evil.com", True), ("http://x", True), ("Call 555", True), ("a\nb", True), ("a\u202eb", True),
])  # fmt: skip
def test_odd_names(name, odd):
    assert bool(website.ODD_NAME.search(name)) == odd


# [name, the text key of what is wrong, or ""]; hotel.spec.ts types the same ones into the form
NAMES = json.loads((Path(__file__).parent / "names.json").read_text())


@pytest.mark.parametrize("name, wrong", [*NAMES, ("John\nSmith", "nameHint"), ("Jo\0hn", "nameHint")])
def test_guest_names(site, name, wrong):
    for body in (ROOM, MESSAGE, MESSAGE | {"topic": "table"}, MESSAGE | {"topic": "spa"}):
        r = client().post(URL, json=body | {"name": name})
        assert (r.status_code, r.json().get("code")) == ((400, "BAD_INPUT") if wrong else (200, None))
    assert [r["name"] for r in login(site["front_desk"]).get(URL).json()] == [name.strip()] * (0 if wrong else 4)


def test_a_name_saved_before_the_rule_still_works(site):
    token = client().post(URL, json=ROOM).json()["token"]
    with owner().begin() as c:
        c.execute(text("UPDATE website_requests SET name = 'QA123' WHERE hotel_id = :h"), {"h": site["id"]})
    assert login(site["front_desk"]).get(URL).json()[0]["name"] == "QA123"
    assert client().post(MINE, json={"token": token}).json()["name"] == "QA123"


def test_staff_see_if_it_is_a_table_or_a_spa_booking(site):
    for topic in ("table", "spa", None):
        assert client().post(URL, json=MESSAGE | {"topic": topic}).status_code == 200
        assert client().post(URL, json=MESSAGE | {"topic": topic, "message": ""}).status_code == 400
    assert client().post(URL, json=MESSAGE | {"email": "other@example.test"}).status_code == 200  # a page from before
    assert client().post(URL, json=MESSAGE | {"topic": "castle"}).status_code == 400
    got = login(site["front_desk"]).get(URL).json()
    assert [(r["topic"], r["message"]) for r in got] == [(k, MESSAGE["message"]) for k in ("table", "spa", None, None)]


PRICES = {"currency": "USD", "standard": 100, "regular": 200, "deluxe": 300, "pickup": 40, "early_checkin": None, "free_cancel_days": 1}
ADMIN = f"{API}/admin/website"
MINE = f"{API}/website/booking"


def test_prices_are_samples_until_the_admin_saves_real_ones(site):
    assert client().get(f"{API}/website/prices").json()["sample"] is True
    ad = login(site["admin"])
    for bad in ({"standard": 0}, {"standard": 9.5}, {"currency": "XXX"}, {"free_cancel_days": 0}, {"free_cancel_days": -1},
                {"free_cancel_days": 1.5}, {"free_cancel_days": 61}, {"free_cancel_days": None}, {"pickup": 0}, {"pickup": 1_000_001}):  # fmt: skip
        assert ad.post(ADMIN, json=PRICES | bad).status_code == 400
    assert login(site["manager"]).post(ADMIN, json=PRICES).status_code == 403
    saved = PRICES | {"sample": False, "last_pickup": 40, "last_early_checkin": 1000}  # the sample price of early check-in is kept for later
    assert ad.post(ADMIN, json=PRICES).json() == saved
    public = client().get(f"{API}/website/prices").json()
    public.pop("today")
    assert ad.get(ADMIN).json() == saved and public == PRICES | {"sample": False}  # the website never gets the last price of an extra that is off
    with owner().begin() as c:
        assert c.execute(text("SELECT count(*) FROM audit_log WHERE hotel_id = :h AND action = 'website_prices_changed'"),
                         {"h": site["id"]}).scalar() == 1  # fmt: skip


def test_an_extra_that_is_off_keeps_its_last_price(site):
    rooms_of(site, ("901", {}))
    ad = login(site["admin"])
    with owner().begin() as c:  # saved before there was a last price
        c.execute(text("UPDATE hotels SET settings = jsonb_build_object('website', CAST(:s AS jsonb)) WHERE id = :h"), {"s": json.dumps(PRICES), "h": site["id"]})
    old = ad.get(ADMIN).json()
    assert old == PRICES | {"sample": False, "last_pickup": None, "last_early_checkin": None}
    assert free().json()["extras"] == {"pickup": 40}  # works the same
    booked = client().post(URL, json=ROOM | {"extras": ["pickup"]}).json()["token"]
    off = PRICES | {"pickup": None, "last_pickup": 7}  # the last price is the server's, never the sender's
    for _ in range(2):  # still there after saving again
        assert ad.post(ADMIN, json=off).json()["last_pickup"] == 40
    assert client().get(f"{API}/website/prices").json()["pickup"] is None and free().json()["extras"] == {}
    assert client().post(URL, json=ROOM | {"another": True, "extras": ["pickup"]}).json()["code"] == "PRICE_CHANGED"
    ad.post(ADMIN, json=PRICES | {"currency": "GBP", "pickup": 55})
    b = client().post(MINE, json={"token": booked}).json()
    assert (b["total"], b["currency"], b["extras"]) == (640, "USD", ["pickup"])  # an old booking keeps its currency and price


def test_total_is_worked_out_by_the_server_and_kept(site):
    rooms_of(site, ("901", {}))
    ad = login(site["admin"])
    ad.post(ADMIN, json=PRICES)
    seen = free(rooms=3).json()
    assert seen == {"currency": "USD", "sample": False, "extras": {"pickup": 40}, "nights": 2, "cancel_until": str(DAY - timedelta(days=1)), "totals": {"any": (100 + 100 + 300) * 2}}
    r = client().post(URL, json=ROOM | {"extras": ["pickup", "pickup"], "total": 1}).json()
    ad.post(ADMIN, json=PRICES | {"deluxe": 999, "free_cancel_days": 60})
    b = client().post(MINE, json={"token": r["token"]}).json()
    assert (b["total"], b["currency"], b["extras"], b["cancel_until"], b["can_cancel"]) == (640, "USD", ["pickup"], str(DAY - timedelta(days=1)), True)
    assert "email" not in b
    card = login(site["front_desk"]).get(URL).json()[0]
    assert (card["total"], card["currency"], card["extras"], card["cancelled_at"]) == (640, "USD", ["pickup"], None)
    assert client().post(URL, json=ROOM | {"another": True, "extras": ["early_checkin"]}).json()["code"] == "PRICE_CHANGED"  # not offered (any more)
    assert client().post(URL, json=ROOM | {"extras": ["helicopter"]}).status_code == 400


def test_guest_cancels_and_the_room_is_free_again(site):
    rooms_of(site, ("901", {}))
    token = client().post(URL, json=ROOM).json()["token"]
    desk = login(site["front_desk"])
    rid = desk.get(URL).json()[0]["id"]
    assert token not in desk.get(URL).text
    desk.post(f"{URL}/{rid}/done")
    assert book() == []
    b = client().post(f"{MINE}/cancel", json={"token": token}).json()
    assert (b["status"], b["can_cancel"]) == ("cancelled", False)
    assert client().post(f"{MINE}/cancel", json={"token": token}).json() == b  # a second tap changes nothing
    again = next(r for r in desk.get(URL).json() if r["id"] == rid)  # back in the list, even after Done
    assert again["cancelled_at"] and again["room_numbers"] == ["901"]
    assert book() == ["901"]
    with owner().begin() as c:  # who pressed Done is not lost
        log = c.execute(text("SELECT action, actor_id, before->>'updated_by', before::text || after::text FROM audit_log "
                             "WHERE row_id = :r ORDER BY at, id"), {"r": rid}).all()  # fmt: skip
    me = str(site["front_desk"])
    assert [x[:3] for x in log] == [("website_request_done", me, "website"), ("website_booking_cancelled", "website", me)]
    assert GUEST["name"] not in str(log) and GUEST["email"] not in str(log)


def test_too_late_to_cancel_and_wrong_codes(site):
    rooms_of(site, ("901", {}))
    with owner().begin() as c:
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": site["id"]}).scalar()
    soon = {"arrive": str(today + timedelta(days=1)), "leave": str(today + timedelta(days=2))}  # the sample rule is 2 days
    assert free(**soon).json()["cancel_until"] is None
    token = client().post(URL, json=ROOM | soon).json()["token"]
    assert client().post(MINE, json={"token": token}).json()["can_cancel"] is False
    r = client().post(f"{MINE}/cancel", json={"token": token})
    assert (r.status_code, r.json()["code"]) == (409, "TOO_LATE")
    for bad, code in (("0" * 32, 404), ("x", 400), (token.upper() + "a", 400)):
        assert client().post(MINE, json={"token": bad}).status_code == code
        assert client().post(f"{MINE}/cancel", json={"token": bad}).status_code == code


def test_a_request_without_a_room_can_be_taken_back(site):
    r = client().post(URL, json=ROOM).json()
    b = client().post(MINE, json={"token": r["token"]}).json()
    assert r["rooms"] == [] and (b["status"], b["total"], b["can_cancel"]) == ("waiting", None, True)
    assert client().post(f"{MINE}/cancel", json={"token": r["token"]}).json()["status"] == "cancelled"


def test_a_changed_price_is_never_booked_unseen(site):
    rooms_of(site, ("901", {}))
    old = free().json()
    seen = {"shown_total": old["totals"]["deluxe"], "shown_currency": old["currency"]}
    login(site["admin"]).post(ADMIN, json=PRICES)
    r = client().post(URL, json=ROOM | seen)
    assert (r.status_code, r.json()["code"]) == (409, "PRICE_CHANGED")
    assert client().post(URL, json=ROOM | {"shown_total": 600, "shown_currency": "INR"}).status_code == 409  # same number, other money
    assert login(site["front_desk"]).get(URL).json() == []
    r = client().post(URL, json=ROOM | {"shown_total": 600, "shown_currency": "USD"}).json()
    assert (r["rooms"], r["total"], r["currency"]) == (["901"], 600, "USD")


def test_any_room_takes_the_cheapest_first(site):
    rooms_of(site, ("001", {"occupancy": "vacant"}))  # deluxe, empty and the lowest number; 101 and 102 are standard with guests
    totals = free().json()["totals"]
    assert totals["any"] == totals["standard"] < totals["deluxe"]
    assert book(room_type=None) == ["101"]


def test_done_on_an_old_card_does_not_hide_a_cancellation(site):
    rooms_of(site, ("901", {}))
    token = client().post(URL, json=ROOM).json()["token"]
    desk = login(site["front_desk"])
    rid = desk.get(URL).json()[0]["id"]
    client().post(f"{MINE}/cancel", json={"token": token})
    assert desk.post(f"{URL}/{rid}/done", json={"cancelled": False}).json()["code"] == "WRONG_STATE"
    assert [r["id"] for r in desk.get(URL).json()] == [rid]
    assert desk.post(f"{URL}/{rid}/done", json={"cancelled": True}).status_code == 204
    assert desk.get(URL).json() == []


def test_the_front_desk_cancels_when_it_is_too_late_online(site):
    rooms_of(site, ("901", {}))
    with owner().begin() as c:
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": site["id"]}).scalar()
    soon = {"arrive": str(today + timedelta(days=1)), "leave": str(today + timedelta(days=2))}
    token = client().post(URL, json=ROOM | soon).json()["token"]
    desk = login(site["front_desk"])
    rid = desk.get(URL).json()[0]["id"]
    desk.post(f"{URL}/{rid}/done")
    assert [r["id"] for r in desk.get(f"{URL}?booked=true").json()] == [rid]
    for who, code in ((client(), 401), (cleaner(site), 403), (login(site["supervisor"]), 403), (login(other_hotel()["manager"]), 404)):
        assert who.post(f"{URL}/{rid}/cancel").status_code == code
    assert desk.post(f"{URL}/{rid}/cancel").status_code == 204
    assert desk.post(f"{URL}/{rid}/cancel").status_code == 409
    assert desk.get(URL).json() == desk.get(f"{URL}?booked=true").json() == []
    assert client().post(MINE, json={"token": token}).json()["status"] == "cancelled"
    assert book(**soon) == ["901"]


def test_last_free_day_answered_requests_and_old_links(site):
    rooms_of(site, ("901", {}))
    with owner().begin() as c:
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": site["id"]}).scalar()
    last = {"arrive": str(today + timedelta(days=2)), "leave": str(today + timedelta(days=3))}  # the sample rule is 2 days
    a = client().post(URL, json=ROOM | last).json()["token"]
    waiting = client().post(URL, json=ROOM | last | {"another": True}).json()["token"]
    desk = login(site["front_desk"])
    desk.post(f"{URL}/{desk.get(URL).json()[1]['id']}/done")
    assert client().post(MINE, json={"token": waiting}).json()["status"] == "answered"
    assert client().post(f"{MINE}/cancel", json={"token": a}).json()["status"] == "cancelled"  # today is the last day
    with owner().begin() as c:
        c.execute(text("UPDATE website_requests SET arrive = :a, leave = :l WHERE hotel_id = :h"),
                  {"a": today - timedelta(days=40), "l": today - timedelta(days=31), "h": site["id"]})  # fmt: skip
    assert client().post(MINE, json={"token": a}).status_code == 404


def test_damaged_prices_do_not_close_the_site_or_the_repair(site):
    with owner().begin() as c:
        c.execute(text("""UPDATE hotels SET settings = '{"website": {"currency": "XXX"}, "language": "en"}' WHERE id = :h"""), {"h": site["id"]})
    assert client().get(f"{API}/website/prices").json()["sample"] is True
    assert client().post(URL, json=MESSAGE).status_code == 200
    assert login(site["admin"]).post(ADMIN, json=PRICES).status_code == 200
    assert client().get(f"{API}/website/prices").json()["sample"] is False
    with owner().begin() as c:
        assert c.execute(text("SELECT settings->>'language' FROM hotels WHERE id = :h"), {"h": site["id"]}).scalar() == "en"


def codes(mail):
    return re.findall(r"/hotel/booking/#([0-9a-f]{32})", plain(mail))


def test_a_lost_link_is_sent_again_only_to_the_same_address(site, outbox):
    rooms_of(site, ("901", {}), ("902", {}))
    first = client().post(URL, json=ROOM).json()["token"]
    second = client().post(URL, json=ROOM | {"arrive": ROOM["leave"], "leave": str(DAY + timedelta(days=3))}).json()["token"]
    gone = client().post(URL, json=ROOM | {"another": True}).json()["token"]
    client().post(f"{MINE}/cancel", json={"token": gone})
    client().post(URL, json=ROOM | {"email": "other@example.test"})
    outbox.clear()
    unknown = client().post(f"{MINE}/find", json={"email": "nobody@example.test"})
    known = client().post(f"{MINE}/find", json={"email": GUEST["email"].upper()})
    assert (unknown.status_code, unknown.content) == (known.status_code, known.content) == (204, b"")
    [(mail, to)] = outbox
    assert to[0].lower() == GUEST["email"]
    new = codes(mail)
    assert len(new) == 2 and not {first, second, gone} & set(new)  # the coming stays; not the cancelled one or another guest's
    assert [client().post(MINE, json={"token": t}).json()["arrive"] for t in new] == [ROOM["arrive"], ROOM["leave"]]
    assert client().post(MINE, json={"token": first}).json()["status"] == "booked"  # the old link still works
    client().post(f"{MINE}/find", json={"email": GUEST["email"]})
    assert len(outbox) == 1  # not twice in 15 minutes
    assert client().post(f"{MINE}/cancel", json={"token": new[0]}).json()["status"] == "cancelled"


def test_find_when_mail_is_broken_off_or_the_address_is_wrong(site, outbox, monkeypatch, capfd):
    rooms_of(site, ("901", {}))
    client().post(URL, json=ROOM)
    outbox.clear()
    monkeypatch.setattr(FakeSMTP, "broken", True)
    assert client().post(f"{MINE}/find", json={"email": GUEST["email"]}).status_code == 204
    monkeypatch.setattr(FakeSMTP, "broken", False)
    client().post(f"{MINE}/find", json={"email": GUEST["email"]})  # the first one never went out: ask again at once
    assert len(outbox) == 1 and codes(outbox[0][0])
    logs = "".join(capfd.readouterr())
    assert GUEST["email"] not in logs and codes(outbox[0][0])[0] not in logs
    assert client().post(f"{MINE}/find", json={"email": "a@b.test,c@d.test"}).status_code == 400
    monkeypatch.delenv("HK_SMTP_HOST")
    assert client().post(f"{MINE}/find", json={"email": GUEST["email"]}).json()["code"] == "MAIL_OFF"


def test_find_works_for_a_booking_from_before_the_links(site, outbox):
    rooms_of(site, ("901", {}))
    client().post(URL, json=ROOM)
    with owner().begin() as c:
        c.execute(text("UPDATE website_requests SET token_hash = NULL, total = NULL, currency = NULL, cancel_until = NULL, extras = NULL "
                       "WHERE hotel_id = :h"), {"h": site["id"]})  # fmt: skip
    outbox.clear()
    client().post(f"{MINE}/find", json={"email": GUEST["email"]})
    b = client().post(MINE, json={"token": codes(outbox[0][0])[0]}).json()
    assert (b["status"], b["total"], b["extras"], b["can_cancel"]) == ("booked", None, [], False)


@pytest.mark.parametrize("change, ok", [
    ({"name": "12345 @@"}, False), ({"name": "999"}, False),
    ({"name": "José"}, True), ({"name": "O'Brien"}, True), ({"name": "Anne-Marie"}, True), ({"name": "राहुल"}, True),
    ({"message": "."}, False), ({"message": " " * 10}, False), ({"message": "." * 10}, False), ({"message": "1234567890"}, False),
    ({"message": "  Too short  "}, False), ({"message": "Parking?"}, False),
    ({"message": "Do you have parking?"}, True), ({"message": "क्या पार्किंग है?"}, True), ({"message": "有停车场吗?请告诉我好吗"}, True),
    ({"message": "Friday, 7 pm, 4 people", "topic": "table"}, True), ({"message": "4", "topic": "table"}, False),
])  # fmt: skip
def test_a_message_needs_a_real_name_and_some_details(site, change, ok):
    r = client().post(URL, json=MESSAGE | change)
    assert r.status_code == (200 if ok else 400), r.text
    assert ok or r.json()["code"] == "BAD_INPUT"
    got = login(site["front_desk"]).get(URL).json()
    assert [x["message"] for x in got] == ([(MESSAGE | change)["message"].strip()] if ok else [])  # refused: nothing is saved
