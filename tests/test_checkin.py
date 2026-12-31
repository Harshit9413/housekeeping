"""Bug 20: a room with a website booking for today shows "Arrival today", and "Check in" makes it Occupied. Real PostgreSQL, fake data."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from api.website import hashed
from db.rooms import change_room
from tests.conftest import owner
from tests.test_auth import add, client, hotel, login  # noqa: F401 (fixture)
from tests.test_tasks_api import API, checkout, cleaner, h, other_hotel, work  # noqa: F401 (fixture)

URL = f"{API}/website/requests"


def sql(q, **p):
    with owner().begin() as c:
        return c.execute(text(q), p)


def change(b, number, **to):
    with owner().begin() as c:
        change_room(c, b["id"], b[number], "user", "test", "test", **to)


@pytest.fixture
def b(h):  # noqa: F811
    """The hotel with two empty, inspected rooms (201, 202) and book(first day, last day from today, ...)."""
    today = sql("SELECT (now() AT TIME ZONE time_zone)::date AS d FROM hotels WHERE id = :h", h=h["id"]).scalar()
    with owner().begin() as c:
        for n in ("201", "202"):
            h[n] = add(c, "rooms", hotel_id=h["id"], number=n, floor=2, condition="inspected")

    def book(start=0, end=2, rooms=("201",), name="Fake Guest", **cols):
        with owner().begin() as c:
            return add(c, "website_requests", hotel_id=h["id"], kind="room", name=name, email="guest@example.test", rooms=len(rooms) or 1, adults=2, children=0,
                       arrive=today + timedelta(days=start), leave=today + timedelta(days=end), room_ids=[h[n] for n in rooms] or None, **cols)  # fmt: skip

    h["book"] = book
    return h


def shown(b, who="manager"):
    return {r["number"]: r["occupancy"] for r in login(b[who]).get(f"{API}/rooms").json()["rooms"]}


def check_in(b, rid, who="front_desk"):
    r = login(b[who]).post(f"{URL}/{rid}/checkin")
    return r.status_code, r.json()["code"] if r.content else None


@pytest.mark.parametrize("start, end, cols, says", [
    (0, 2, {}, "arrival_today"), (-1, 1, {}, "arrival_today"),  # booked from yesterday: still expected
    (1, 2, {}, "vacant"), (-2, 0, {}, "vacant"),  # tomorrow; over today
    (0, 2, {"rooms": ()}, "vacant"),  # no room was free
])  # fmt: skip
def test_a_room_booked_for_today_shows_arrival_today(b, start, end, cols, says):
    rid = b["book"](start, end, **cols)
    for who in ("manager", "supervisor", "front_desk"):
        assert shown(b, who) == {"101": "occupied", "102": "occupied", "201": says, "202": "vacant"}
    assert {r["number"]: r["occupancy"] for r in login(b["admin"]).get(f"{API}/admin/rooms").json()}["201"] == says
    card = login(b["front_desk"]).get(URL).json()[0]
    assert (card["id"], card["due_in"], card["not_ready"], card["checked_in_at"]) == (str(rid), says == "arrival_today", None, None)
    if says == "vacant":
        assert check_in(b, rid) == (409, "WRONG_STATE")


def test_a_cancelled_booking_takes_the_arrival_away(b):
    rid = b["book"]()
    assert shown(b)["201"] == "arrival_today"
    assert login(b["front_desk"]).post(f"{URL}/{rid}/cancel").status_code == 204
    assert shown(b)["201"] == "vacant"
    assert check_in(b, rid) == (409, "WRONG_STATE")


def test_check_in_then_check_out(b):
    rid = b["book"](rooms=("201", "202"))
    change(b, "201", arrival_at=datetime.now(timezone.utc))
    assert check_in(b, rid) == (204, None)
    work()
    assert [shown(b)[n] for n in ("201", "202")] == ["occupied"] * 2
    room = next(r for r in login(b["front_desk"]).get(f"{API}/rooms").json()["rooms"] if r["number"] == "201")
    assert room["arrival_at"] is None and room["condition"] == "inspected"  # the guest is not expected any more
    assert sql("SELECT count(*) FROM room_status_history WHERE room_id = :r AND to_occupancy = 'occupied'", r=b["201"]).scalar() == 1
    assert sql("SELECT count(*) FROM audit_log WHERE hotel_id = :h AND action = 'website_booking_checked_in'", h=b["id"]).scalar() == 1
    card = login(b["front_desk"]).get(URL).json()[0]
    assert card["checked_in_at"] and not card["due_in"]
    assert check_in(b, rid) == (409, "WRONG_STATE")
    assert login(b["front_desk"]).post(f"{URL}/{rid}/cancel").status_code == 409  # a guest who is here checks out
    checkout(b, "201")  # they leave early: the old booking does not make it an arrival again
    assert [shown(b)[n] for n in ("201", "202")] == ["vacant", "occupied"]


def test_a_guest_who_is_here_cannot_cancel_online(b):
    sql("UPDATE hotels SET created_at = (SELECT min(created_at) FROM hotels) - interval '1 day' WHERE id = :h", h=b["id"])  # the website's hotel
    token = "a" * 32
    rid = b["book"](token_hash=hashed(token), cancel_until=datetime.now(timezone.utc).date() + timedelta(days=1))  # free until after today
    look = lambda: client().post(f"{API}/website/booking", json={"token": token}).json()["can_cancel"]  # noqa: E731
    assert look() is True
    assert check_in(b, rid) == (204, None)
    assert look() is False
    r = client().post(f"{API}/website/booking/cancel", json={"token": token})
    assert (r.status_code, r.json()["code"]) == (409, "TOO_LATE")


def test_two_taps_at_once_check_in_once(b):
    rid = b["book"]()
    with ThreadPoolExecutor(3) as pool:
        got = list(pool.map(lambda _: check_in(b, rid), range(3)))
    assert sorted(got, key=str) == [(204, None), (409, "WRONG_STATE"), (409, "WRONG_STATE")]


def test_no_check_in_to_a_closed_room_or_while_a_guest_is_in_it(b):
    both = b["book"](rooms=("201", "202"))
    change(b, "202", occupancy="due_out")
    assert shown(b)["202"] == "due_out"  # the guest before is still there
    assert check_in(b, both) == (409, "ROOM_NOT_EMPTY")
    change(b, "202", occupancy="vacant", condition="out_of_service")
    assert check_in(b, both) == (409, "ROOM_CLOSED")
    change(b, "202", condition="inspected")
    with owner().begin() as c:
        p = add(c, "repairs", hotel_id=b["id"], room_id=b["202"], item="leak", blocks_room=True)
    assert check_in(b, both) == (409, "ROOM_CLOSED")
    work()
    assert [shown(b)[n] for n in ("201", "202")] == ["arrival_today"] * 2  # none of the rooms was changed
    sql("UPDATE repairs SET fixed_at = now() WHERE id = :p", p=p)
    assert check_in(b, both) == (204, None)


def test_a_room_that_is_not_ready_is_named(b):
    b["book"](rooms=("201", "202"))
    change(b, "202", condition="dirty")
    assert login(b["front_desk"]).get(URL).json()[0]["not_ready"] == ["202"]


def test_who_may_check_in(b):
    rid = b["book"]()
    assert client().post(f"{URL}/{rid}/checkin").status_code == 401
    assert cleaner(b).post(f"{URL}/{rid}/checkin").status_code == 403
    assert check_in(b, rid, "supervisor")[0] == 403
    assert login(other_hotel()["manager"]).post(f"{URL}/{rid}/checkin").status_code == 404
    assert check_in(b, rid, "manager") == (204, None)


def test_done_check_in_and_new_prices_keep_what_was_booked(b):
    """Bug 24: Booked stays gets the same details as the open request."""
    sql("UPDATE hotels SET created_at = (SELECT min(created_at) FROM hotels) - interval '1 day' WHERE id = :h", h=b["id"])  # the website's hotel
    with owner().begin() as c:
        for n in range(901, 906):
            add(c, "rooms", hotel_id=b["id"], number=str(n), floor=9, room_type="deluxe", condition="inspected")
    today = sql("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h", h=b["id"]).scalar()
    stay = {"kind": "room", "email": "guest@example.test", "room_type": "deluxe", "arrive": str(today), "leave": str(today + timedelta(days=2)), "another": True}
    for more in ({"name": "Plain", "rooms": 1, "adults": 2, "children": 0}, {"name": "Extras", "rooms": 1, "adults": 1, "children": 1, "extras": ["pickup", "early_checkin"]},
                 {"name": "Three", "rooms": 3, "adults": 5, "children": 1}):  # fmt: skip
        assert client().post(URL, json=stay | more).status_code == 200
    b["book"](name="Old")  # from before prices were saved
    desk = login(b["front_desk"])

    def look(booked):
        return {r["name"]: {k: v for k, v in r.items() if k not in ("checked_in_at", "due_in", "not_ready")} for r in desk.get(URL, params={"booked": booked}).json()}

    before = look(False)
    one = before["Plain"]["total"]
    assert (before["Plain"]["extras"], before["Extras"]["extras"]) == ([], ["early_checkin", "pickup"]) and before["Extras"]["total"] > one
    assert len(before["Three"]["room_numbers"]) == 3 and before["Three"]["total"] == 3 * one
    assert (before["Old"]["total"], before["Old"]["extras"]) == (None, None)
    for r in before.values():
        assert desk.post(f"{URL}/{r['id']}/done", json={}).status_code == 204
    assert (look(False), look(True)) == ({}, before)
    prices = {"currency": "INR", "standard": 1, "regular": 1, "deluxe": 1, "pickup": 1, "early_checkin": 1, "free_cancel_days": 1}
    assert login(b["admin"]).post(f"{API}/admin/website", json=prices).status_code < 300
    for r in before.values():
        assert check_in(b, r["id"]) == (204, None)
    assert look(True) == before
