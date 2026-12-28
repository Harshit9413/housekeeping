"""P3-T23 / P3-T24: the admin's setup screen. Fake data only. Never print a secret."""

import uuid

from sqlalchemy import text

from tests.conftest import owner
from tests.test_auth import add, client, hotel, login, pin_login  # noqa: F401 (fixture)
from tests.test_tasks_api import other_hotel

A = "/api/v1/admin"
HOTEL = {"name": "Fake Hotel 2", "time_zone": "Europe/London", "photo_keep_days": 30,
         "lost_item_hold_days": None, "pms_writeback_as": "inspected"}  # fmt: skip


def audits(hotel_id, table):
    with owner().connect() as c:
        return c.execute(text("SELECT action, actor_type, before IS NOT NULL FROM audit_log "
                              "WHERE hotel_id = :h AND table_name = :t ORDER BY at, id"), {"h": hotel_id, "t": table}).all()  # fmt: skip


def other_admin():
    """A logged-in admin of a second fake hotel."""
    m = other_hotel()["manager"]
    with owner().begin() as c:
        h = c.execute(text("SELECT hotel_id FROM users WHERE id = :u"), {"u": m}).scalar_one()
        role = add(c, "roles", hotel_id=h, name="admin")
        c.execute(text("UPDATE users SET role_id = :r WHERE id = :u"), {"r": role, "u": m})
    return login(m)


def test_only_the_admin_gets_in(hotel):  # noqa: F811
    for role in ("manager", "supervisor", "front_desk"):
        assert login(hotel[role]).get(f"{A}/users").status_code == 403
    staff = client()
    assert pin_login(staff, hotel["staff"]).status_code == 200
    assert staff.get(f"{A}/rooms").status_code == 403
    assert client().get(f"{A}/hotel").status_code == 401


def test_hotel_settings(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    assert ad.get(f"{A}/hotel").json()["name"] == "Fake Hotel"
    assert ad.post(f"{A}/hotel", json=HOTEL | {"time_zone": "Mars/Base"}).json()["code"] == "BAD_TIME_ZONE"
    assert ad.post(f"{A}/hotel", json=HOTEL | {"photo_keep_days": 0}).status_code == 400
    assert ad.post(f"{A}/hotel", json=HOTEL).json() == HOTEL
    assert ad.get(f"{A}/hotel").json() == HOTEL
    assert audits(hotel["id"], "hotels") == [("hotel_changed", "user", True)]


def test_add_users_shows_the_secret_once_and_they_can_log_in(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    mail = f"fd-{uuid.uuid4().hex[:8]}@example.test"
    assert ad.post(f"{A}/users", json={"display_name": "New desk", "role": "front_desk"}).json()["code"] == "BAD_INPUT"
    assert ad.post(f"{A}/users", json={"display_name": "New cleaner", "role": "staff", "email": mail}).json()["code"] == "BAD_INPUT"
    assert ad.post(f"{A}/users", json={"display_name": "a\x00b", "role": "staff"}).json()["code"] == "BAD_INPUT"
    web = ad.post(f"{A}/users", json={"display_name": "New desk", "role": "front_desk", "email": mail}).json()
    assert client().post("/api/v1/auth/login", json={"email": mail, "password": web["secret"]}).status_code == 200
    assert ad.post(f"{A}/users", json={"display_name": "Copy", "role": "manager", "email": mail}).json()["code"] == "EMAIL_TAKEN"

    phone = ad.post(f"{A}/users", json={"display_name": "New cleaner", "role": "staff"}).json()
    assert pin_login(client(), phone["user_id"], phone["secret"]).status_code == 200
    listed = {u["id"]: u for u in ad.get(f"{A}/users").json()}
    assert not any("hash" in k or "secret" in k for u in listed.values() for k in u)
    assert listed[phone["user_id"]]["has_pin"] is True
    with owner().connect() as c:  # the new cleaner can get rooms from agent #1: a worker row and shifts
        s = c.execute(text("SELECT staff_kind, max_credits_per_shift, (SELECT count(*) FROM shifts WHERE staff_id = s.id) "
                           "FROM staff s WHERE user_id = :u"), {"u": phone["user_id"]}).one()  # fmt: skip
        assert tuple(s) == ("cleaner", 8, 30)
        assert c.execute(text("SELECT count(*) FROM audit_log WHERE after::text LIKE :s"), {"s": f"%{phone['secret']}%"}).scalar() == 0
    assert [a[0] for a in audits(hotel["id"], "users")] == ["user_added", "user_added"]


def test_change_role_and_turn_off(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    sup = login(hotel["supervisor"])
    u = hotel["supervisor"]
    assert ad.post(f"{A}/users/{hotel['admin']}", json={"is_active": False}).json()["code"] == "NOT_YOURSELF"
    assert ad.post(f"{A}/users/{u}", json={"role": "staff"}).json()["code"] == "ROLE_GROUP"
    assert ad.post(f"{A}/users/{uuid.uuid4()}", json={"is_active": False}).status_code == 404
    assert ad.post(f"{A}/users/{u}", json={"role": "manager"}).json() == {"role": "manager", "is_active": True}
    assert ad.post(f"{A}/users/{u}", json={"is_active": False}).json() == {"role": "manager", "is_active": False}
    assert sup.get("/api/v1/auth/me").status_code == 401  # turned off: the session stops at once
    assert ad.post(f"{A}/users/{hotel['staff']}", json={"is_active": False}).status_code == 200
    with owner().connect() as c:  # agent #1 skips a worker who is off
        assert c.execute(text("SELECT is_active FROM staff WHERE user_id = :u"), {"u": hotel["staff"]}).scalar() is False
    assert [a[0] for a in audits(hotel["id"], "users")] == ["user_changed"] * 3
    # PIN reset reuses /auth/pin-reset
    assert ad.post("/api/v1/auth/pin-reset", json={"user_id": str(hotel["maintenance"]), "new_pin": "135790"}).status_code == 204
    assert pin_login(client(), hotel["maintenance"], "135790").status_code == 200


def test_rooms(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    r = ad.post(f"{A}/rooms", json={"number": " 301 ", "floor": 3}).json()
    assert (r["number"], r["room_type"]) == ("301", "standard")
    assert ad.post(f"{A}/rooms", json={"number": "301", "floor": 3}).json()["code"] == "ROOM_NUMBER_TAKEN"
    good = {"number": "304", "floor": 3, "room_type": "standard"}
    for bad in ({"number": ""}, {"number": "ugy"}, {"number": "30a"}, {"number": "0"}, {"number": "1000"}, {"number": "-1"},
                {"floor": 26}, {"floor": -1}, {"room_type": "suite"}, {"room_type": ""}):  # fmt: skip
        assert ad.post(f"{A}/rooms", json=good | bad).status_code == 400, bad
        assert ad.post(f"{A}/rooms/{r['id']}", json=good | bad).status_code == 400, bad
    ad.post(f"{A}/rooms", json={"number": "302", "floor": 3})
    assert ad.post(f"{A}/rooms/{r['id']}", json={"number": "302", "floor": 3}).json()["code"] == "ROOM_NUMBER_TAKEN"
    assert ad.post(f"{A}/rooms/{r['id']}", json={"number": "999", "floor": 25, "room_type": "deluxe"}).status_code == 200
    assert ad.post(f"{A}/rooms/{uuid.uuid4()}", json={"number": "9", "floor": 0}).status_code == 404
    rooms = ad.get(f"{A}/rooms").json()
    assert [(x["number"], x["room_type"], x["occupancy"], x["condition"]) for x in rooms] == [
        ("302", "standard", "vacant", "dirty"), ("999", "deluxe", "vacant", "dirty")]  # fmt: skip
    assert [a[0] for a in audits(hotel["id"], "rooms")] == ["room_added", "room_added", "room_changed"]
    # another hotel's admin cannot see or change this hotel's rooms or users (hotel wall)
    other = other_admin()
    assert other.post(f"{A}/rooms/{r['id']}", json={"number": "9", "floor": 0}).status_code == 404
    assert other.post(f"{A}/users/{hotel['staff']}", json={"is_active": False}).status_code == 404
    assert r["id"] not in [x["id"] for x in other.get(f"{A}/rooms").json()]


def test_rules_are_new_versions_and_checklist_is_read_only(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    assert ad.get(f"{A}/rules").json() == {"version": 0, "rules": None}
    assert ad.post(f"{A}/rules", json={"R2": False, "R3": True}).json()["version"] == 1
    got = ad.post(f"{A}/rules", json={"R2": True, "R3": False}).json()
    assert got == {"version": 2, "rules": {"R1": True, "R4": True, "R5": True, "R6": True, "R2": True, "R3": False}}
    assert ad.get(f"{A}/rules").json() == got
    assert ad.post(f"{A}/rules", json={"R2": True, "R3": False, "R1": False}).json()["version"] == 3  # R1 ignored: always on
    assert ad.get(f"{A}/rules").json()["rules"]["R1"] is True
    assert [a[0] for a in audits(hotel["id"], "readiness_rule_sets")] == ["rules_changed"] * 3
    assert [i["id"] for i in ad.get(f"{A}/checklist").json()][:2] == ["bed", "bathroom"]
