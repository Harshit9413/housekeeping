"""Bugs 55 to 63: Admin > Rooms. Add, edit, turn off, delete, and why a room is out of service. Fake data only."""

import uuid

import pytest
from sqlalchemy import text

from tests.conftest import owner
from tests.test_admin import audits, other_admin
from tests.test_assign_api import task
from tests.test_auth import add, client, hotel, login, pin_login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_tasks_api import API, change, checkout, cleaner, damage, h, work  # noqa: F401 (fixture)
from tests.test_website_api import ROOM, book, free, rooms_of, site  # noqa: F401 (fixture)

A = f"{API}/admin/rooms"
NEW = {"number": "701", "floor": 7, "room_type": "deluxe"}


def one(ad, number):
    return next(r for r in ad.get(A).json() if r["number"] == number)


def code(r):
    return r.status_code if r.status_code < 300 else r.json()["code"]


def switch(ad, room_id, on):
    return code(ad.post(f"{A}/{room_id}/switch", json={"on": on}))


def rows(sql, **p):
    with owner().begin() as c:
        return c.execute(text(sql), p)


def on_board(cl, number):
    return number in [r["number"] for r in cl.get(f"{API}/rooms").json()["rooms"]]


def test_add_needs_every_field_and_a_free_number(h):  # noqa: F811
    ad = login(h["admin"])
    for missing in NEW:
        assert code(ad.post(A, json={k: v for k, v in NEW.items() if k != missing})) == "BAD_INPUT", missing
    assert code(ad.post(A, json=NEW)) == 201
    assert code(ad.post(A, json=NEW)) == "ROOM_NUMBER_TAKEN"
    for number, floor in (("1001", 10), ("9999", 99), ("154", 0), ("5", 0)):  # 154 on floor 0: the screen asks first, the server allows it
        assert code(ad.post(A, json=NEW | {"number": number, "floor": floor})) == 201
    assert [r["number"] for r in ad.get(A).json()] == ["5", "154", "101", "102", "701", "1001", "9999"]  # by floor, then as numbers


def test_a_new_number_keeps_bookings_repairs_and_history(site):  # noqa: F811
    rooms_of(site, ("901", {}))
    ad, boss = login(site["admin"]), login(site["manager"])
    assert book() == ["901"]
    r = one(ad, "901")
    assert boss.post(f"{API}/rooms/{r['id']}/damage", json={"item": "leak"}).status_code == 204
    assert code(ad.post(f"{A}/{r['id']}", json={"number": "1205", "floor": 12, "room_type": "deluxe"})) == 200
    now = one(ad, "1205")
    assert (now["id"], now["booked"], now["problem"], now["history"]) == (r["id"], 1, "leak", True)
    assert login(site["front_desk"]).get(f"{API}/website/requests").json()[0]["room_numbers"] == ["1205"]
    assert [x["number"] for x in boss.get(f"{API}/repairs").json()] == ["1205"]


def test_off_hides_the_room_and_on_brings_it_back(site):  # noqa: F811
    ad, sup, worker = login(site["admin"]), login(site["supervisor"]), cleaner(site)
    room = ad.post(A, json=NEW).json()["id"]
    work()
    assert one(ad, "701")["task_status"] == "assigned" and "701" in [t["number"] for t in worker.get(f"{API}/tasks/mine").json()]
    assert "deluxe" in free().json()["totals"]
    assert switch(ad, room, False) == switch(ad, room, False) == 204  # twice is once
    work()
    assert "deluxe" not in free().json()["totals"] and book() == []
    assert not on_board(sup, "701") and not on_board(login(site["front_desk"]), "701")
    assert "701" not in [t["number"] for t in worker.get(f"{API}/tasks/mine").json()]
    assert code(sup.post(f"{API}/tasks/assign", json={"room_ids": [room], "staff_id": str(rows("SELECT id FROM staff WHERE user_id = :u", u=site["staff"]).scalar_one())})) == "CANNOT_MOVE"
    assert one(ad, "701")["turned_off"] is True
    assert switch(ad, room, True) == 204
    work()
    assert "deluxe" in free().json()["totals"] and on_board(sup, "701")
    assert task(sup, "701")["task_status"] == "assigned" and one(ad, "701")["turned_off"] is False
    assert [a[0] for a in audits(site["id"], "rooms")] == ["room_added", "room_turned_off", "room_turned_on"]


def test_a_room_in_use_is_not_turned_off_or_deleted(site):  # noqa: F811
    ad = login(site["admin"])
    rooms_of(site, ("901", {}), ("902", {"occupancy": "due_out"}), ("903", {"occupancy": "arrival_today"}))
    assert book() == ["901"]
    for number, why in (("101", "GUEST_IN_ROOM"), ("902", "GUEST_IN_ROOM"), ("901", "ROOM_BOOKED"), ("903", "GUEST_EXPECTED")):
        r = one(ad, number)
        assert switch(ad, r["id"], False) == why
        assert code(ad.delete(f"{A}/{r['id']}")) == why
        assert one(ad, number)["turned_off"] is False
    assert one(ad, "901")["booked"] == 1 and one(ad, "101")["guest"] is True and one(ad, "903")["expected"] is True
    assert rows("SELECT count(*) FROM website_requests WHERE hotel_id = :h AND cancelled_at IS NULL AND cardinality(room_ids) = 1", h=site["id"]).scalar() == 1
    rows("UPDATE website_requests SET cancelled_at = now() WHERE hotel_id = :h", h=site["id"])
    assert code(ad.delete(f"{A}/{one(ad, '901')['id']}")) == "ROOM_HAS_HISTORY"  # a cancelled booking is history too
    assert switch(ad, one(ad, "901")["id"], False) == 204


def test_a_guest_who_checked_in_and_left_early_does_not_hold_the_room(site):  # noqa: F811
    ad = login(site["admin"])
    rooms_of(site, ("901", {}))
    book()
    rows("UPDATE website_requests SET checked_in_at = now() WHERE hotel_id = :h", h=site["id"])
    assert switch(ad, one(ad, "901")["id"], False) == "ROOM_BOOKED"  # the worker has not set Occupied yet
    rows("UPDATE website_requests SET checked_in_at = now() - interval '1 day' WHERE hotel_id = :h", h=site["id"])
    assert switch(ad, one(ad, "901")["id"], False) == 204


def test_delete_only_a_room_that_was_never_used(h):  # noqa: F811
    ad = login(h["admin"])
    room = ad.post(A, json=NEW).json()["id"]
    work()
    assert one(ad, "701")["history"] is False and one(ad, "701")["task_status"] == "assigned"  # the automatic first task only
    assert code(ad.delete(f"{A}/{room}")) == 204
    assert "701" not in [r["number"] for r in ad.get(A).json()] and code(ad.delete(f"{A}/{room}")) == "NOT_FOUND"
    assert rows("SELECT (SELECT count(*) FROM tasks WHERE room_id = :r) + (SELECT count(*) FROM room_status_history WHERE room_id = :r)", r=room).scalar() == 0
    assert audits(h["id"], "rooms")[-1] == ("room_deleted", "user", True)

    quick = ad.post(A, json=NEW).json()["id"]  # deleted before the worker saw it: the waiting event does nothing
    assert code(ad.delete(f"{A}/{quick}")) == 204
    work()
    left = "SELECT j.status FROM jobs j JOIN events_outbox e ON e.id::text = j.payload->>'event_id' WHERE e.payload->>'room_id' = :r"
    assert set(rows(left, r=quick).scalars()) == {"done"}


@pytest.mark.parametrize("what", ["repair", "cleaning", "lost", "status"])
def test_a_used_room_is_not_deleted(h, what):  # noqa: F811
    ad = login(h["admin"])
    room = ad.post(A, json=NEW).json()["id"]
    work()
    if what == "repair":
        assert login(h["manager"]).post(f"{API}/rooms/{room}/damage", json={"item": "leak"}).status_code == 204
    elif what == "cleaning":
        me = cleaner(h)
        tid = next(t["id"] for t in me.get(f"{API}/tasks/mine").json() if t["number"] == "701")
        assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    elif what == "lost":
        with owner().begin() as c:
            add(c, "loss_reports", hotel_id=h["id"], room_id=room, description="Black charger", category="other", lost_on=c.execute(text("SELECT current_date")).scalar())
    else:
        assert login(h["manager"]).post(f"{API}/rooms/{room}/change", json={"action": "out_of_order"}).status_code == 204
        work()
    assert one(ad, "701")["history"] is True
    assert code(ad.delete(f"{A}/{room}")) == "ROOM_HAS_HISTORY"
    assert one(ad, "701")["id"] == room  # still there
    assert switch(ad, room, False) == 204


def test_why_a_room_is_out_of_service(h):  # noqa: F811
    ad = login(h["admin"])
    reason = lambda: (lambda r: (r["condition"], r["problem"], r["since"], r["waiting"], r["more"]))(one(ad, "101"))  # noqa: E731
    assert reason()[1:] == (None, None, False, 0)
    damage(h["manager"], h, "101", "light", blocks_room=False)
    assert reason()[:2] == ("clean", "light")  # it does not close the room, so the screen shows no reason
    damage(h["manager"], h, "101", "broken_furniture")
    rows("UPDATE repairs SET created_at = '2026-12-28 20:00+00' WHERE hotel_id = :h AND item = 'broken_furniture'", h=h["id"])  # 29 Dec in Kolkata
    assert reason() == ("out_of_service", "broken_furniture", "29 Dec 2026", False, 0)
    damage(h["manager"], h, "101", "leak")
    assert reason() == ("out_of_service", "broken_furniture", "29 Dec 2026", False, 1)  # the oldest and "+1 more"
    assert change(h["manager"], h, "102", "out_of_service").status_code == 204
    work()
    assert (one(ad, "102")["condition"], one(ad, "102")["problem"]) == ("out_of_service", None)  # closed by hand: no reason saved


def test_a_repair_that_waits_for_the_check_is_a_reason_too(h):  # noqa: F811
    """Room 101 on the live demo: closed by hand, its repair is fixed, and nobody checked it yet."""
    ad = login(h["admin"])
    why = lambda: (lambda r: (r["condition"], r["problem"], r["since"], r["waiting"], r["more"]))(one(ad, "101"))  # noqa: E731
    damage(h["manager"], h, "101", "light")
    rows("UPDATE repairs SET created_at = '2026-12-24 12:00+00', fixed_at = '2026-12-24 13:22+00' WHERE hotel_id = :h", h=h["id"])
    assert why()[0] == "clean"  # fixed: this repair does not close the room any more
    assert change(h["manager"], h, "101", "out_of_service").status_code == 204
    work()
    assert why() == ("out_of_service", "light", "24 Dec 2026", True, 0)
    damage(h["manager"], h, "101", "leak")
    assert (why()[1], why()[3], why()[4]) == ("leak", False, 1)  # what closes the room now comes first
    rows("UPDATE repairs SET fixed_at = now(), checked_at = now(), outcome = 'good' WHERE hotel_id = :h", h=h["id"])
    assert why() == ("out_of_service", None, None, False, 0)  # really no repair left


def test_only_the_admin_of_this_hotel(h):  # noqa: F811
    ad = login(h["admin"])
    room = ad.post(A, json=NEW).json()["id"]
    phone = client()
    assert pin_login(phone, h["staff"]).status_code == 200
    for who, want in ((phone, 403), (client(), 401), (other_admin(), 404), *((login(h[r]), 403) for r in ("manager", "supervisor", "front_desk"))):
        assert who.post(f"{A}/{room}/switch", json={"on": False}).status_code == want
        assert who.delete(f"{A}/{room}").status_code == want
        assert who.post(f"{A}/{room}", json=NEW).status_code == want
    assert one(ad, "701")["turned_off"] is False
    assert switch(ad, uuid.uuid4(), False) == switch(ad, uuid.uuid4(), True) == "NOT_FOUND"
    assert switch(ad, room, "no") == "BAD_INPUT"
