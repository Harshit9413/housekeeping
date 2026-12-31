"""Bugs 88 and 89: a checkout also checks out the website booking, and can be taken back for a short time. Real PostgreSQL, fake data."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pytest

from tests.test_auth import add, client, hotel, login  # noqa: F401 (fixture)
from tests.conftest import owner
from tests.test_checkin import URL, b, change, check_in, shown, sql  # noqa: F401 (fixture)
from tests.test_guest_requests_api import ask, token
from tests.test_tasks_api import API, checkout, cleaner, damage, h, other_hotel, work  # noqa: F401 (fixture)


def undo(b, room, who="manager"):
    r = login(b[who]).post(f"{API}/rooms/{b[room]}/checkout/undo")
    work()
    return r.status_code, r.json()["code"] if r.content else None


def stay(b, rid):
    return sql("SELECT checked_in_at, checked_out_at FROM website_requests WHERE id = :i", i=rid).one()


def room_row(b, n):
    return sql("SELECT occupancy, condition, dnd, refused_service, green_on FROM rooms WHERE id = :r", r=b[n]).one()


def newest_task(b, n):
    return sql("SELECT status, staff_id, priority, priority_reason FROM tasks WHERE room_id = :r ORDER BY id DESC LIMIT 1", r=b[n]).first()


def names(b, **params):
    return [r["name"] for r in login(b["front_desk"]).get(URL, params=params).json()]


def test_checkout_also_checks_out_the_booking(b):
    rid = b["book"](name="One Room")
    assert check_in(b, rid) == (204, None)
    work()
    assert login(b["front_desk"]).post(f"{URL}/{rid}/done", json={}).status_code == 204
    assert (names(b, booked=True), names(b, past=True)) == (["One Room"], [])
    r = login(b["manager"]).post(f"{API}/rooms/{b['201']}/checkout")
    assert r.status_code == 204 and stay(b, rid).checked_out_at  # one step: before the worker ran
    assert (names(b, booked=True), names(b, past=True)) == ([], ["One Room"])
    who = sql("SELECT action, actor_id FROM audit_log WHERE hotel_id = :h AND action IN ('room_checked_out', 'website_booking_checked_out') ORDER BY action", h=b["id"]).all()
    assert [tuple(x) for x in who] == [("room_checked_out", str(b["manager"])), ("website_booking_checked_out", str(b["manager"]))]


def test_several_rooms_only_when_the_last_one_is_out(b):
    rid = b["book"](rooms=("201", "202"))
    check_in(b, rid)
    work()
    checkout(b, "201")
    assert stay(b, rid).checked_out_at is None
    checkout(b, "202")
    assert stay(b, rid).checked_out_at
    assert undo(b, "202") == (204, None)
    assert stay(b, rid).checked_out_at is None and shown(b)["202"] == "occupied"
    checkout(b, "202")  # again, for real
    assert stay(b, rid).checked_out_at


def test_the_last_two_rooms_at_the_same_moment(b):
    rid = b["book"](rooms=("201", "202"))
    check_in(b, rid)
    work()
    boss = [login(b["manager"]) for _ in range(2)]
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda x: x[0].post(f"{API}/rooms/{b[x[1]]}/checkout").status_code, zip(boss, ("201", "202"))))
    assert got == [204, 204] and stay(b, rid).checked_out_at


def test_an_old_wrong_booking_is_never_changed(b):
    """Checked in, its room checked out before 0032: the next guest's checkout must not touch it."""
    old = b["book"](-1, 1, name="Old")
    check_in(b, old)
    work()
    checkout(b, "201")
    sql("UPDATE website_requests SET checked_out_at = NULL WHERE id = :i", i=old)  # as the old code left it
    change(b, "201", occupancy="occupied")  # a walk-in guest, no booking
    checkout(b, "201")
    assert stay(b, old).checked_out_at is None


def test_undo_puts_everything_back(b):
    rid = b["book"]()
    check_in(b, rid)
    work()
    assert ask(token(b, "201")).status_code == 201 and ask(token(b, "201"), "something_broken").status_code == 201
    today = sql("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h", h=b["id"]).scalar()
    change(b, "201", dnd=True, green_on=today)
    before = room_row(b, "201")
    assert before == ("occupied", "inspected", True, False, today)
    checkout(b, "201")
    assert room_row(b, "201") == ("vacant", "dirty", False, False, None)
    assert [t["number"] for t in cleaner(b).get(f"{API}/tasks/mine").json()] == ["201"]
    assert undo(b, "201") == (204, None)
    assert room_row(b, "201") == before and stay(b, rid).checked_out_at is None
    assert cleaner(b).get(f"{API}/tasks/mine").json() == [] and newest_task(b, "201").status == "not_ready"
    page = client().post(f"{API}/guest/room", json={"token": token(b, "201")}).json()
    assert [o["item"] for o in page["open"]] == ["towels", "something_broken"]  # the guest's own requests are open again
    by = sql("SELECT created_by FROM events_outbox WHERE hotel_id = :h AND event_name = 'checkout_undone'", h=b["id"]).scalars().all()
    assert by == [str(b["manager"])]
    assert undo(b, "201") == (409, "UNDO_TOO_LATE")  # only once
    checkout(b, "201")  # and a real checkout works again
    assert room_row(b, "201")[:2] == ("vacant", "dirty") and newest_task(b, "201").status == "assigned"


def test_undo_gives_a_stay_over_its_own_task_back(b):
    """The room had a cleaning before the checkout: same cleaner, same place in the list."""
    change(b, "102", condition="inspected")
    assert login(b["supervisor"]).post(f"{API}/rooms/{b['102']}/change", json={"action": "needs_cleaning"}).status_code == 204
    work()
    before = newest_task(b, "102")
    assert before.status == "assigned" and before.priority_reason == "stay-over"
    checkout(b, "102")
    assert newest_task(b, "102").priority_reason == "departure"
    assert undo(b, "102") == (204, None)
    assert newest_task(b, "102") == before


def test_undo_before_the_worker_ran(b):
    before = room_row(b, "101")
    assert login(b["manager"]).post(f"{API}/rooms/{b['101']}/checkout").status_code == 204
    assert login(b["manager"]).post(f"{API}/rooms/{b['101']}/checkout").json()["code"] == "TRY_AGAIN"  # a double click
    assert undo(b, "101") == (204, None)
    assert room_row(b, "101") == before


def test_undo_is_refused(b):
    assert undo(b, "101") == (409, "UNDO_TOO_LATE")  # no checkout at all
    checkout(b, "101")
    for who, says in (("front_desk", 403), ("supervisor", 403), ("admin", 403)):
        assert undo(b, "101", who)[0] == says
    assert client().post(f"{API}/rooms/{b['101']}/checkout/undo").status_code == 401
    assert login(other_hotel()["manager"]).post(f"{API}/rooms/{b['101']}/checkout/undo").status_code == 404
    me = cleaner(b)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    assert undo(b, "101") == (409, "CLEANING_STARTED")
    assert shown(b)["101"] == "vacant"
    checkout(b, "102")
    sql("UPDATE events_outbox SET created_at = created_at - interval '36 seconds' WHERE event_name = 'pms.checkout' AND payload->>'room_id' = :r", r=str(b["102"]))
    assert undo(b, "102") == (409, "UNDO_TOO_LATE")


def test_a_new_guest_stops_undo_and_an_undo_stops_a_new_guest(b):
    change(b, "201", occupancy="occupied")
    rid = b["book"]()
    checkout(b, "201")
    assert check_in(b, rid) == (204, None)
    assert undo(b, "201") == (409, "NEW_GUEST")
    change(b, "202", occupancy="occupied")
    two = b["book"](rooms=("202",))
    checkout(b, "202")
    assert login(b["manager"]).post(f"{API}/rooms/{b['202']}/checkout/undo").status_code == 204
    assert check_in(b, two) == (409, "ROOM_NOT_EMPTY")  # the worker has not put the guest back yet
    work()
    assert shown(b)["202"] == "occupied"
