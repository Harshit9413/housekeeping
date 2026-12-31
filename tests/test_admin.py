"""P3-T23 / P3-T24: the admin's setup screen. Fake data only. Never print a secret."""

import json
import threading
import time
import uuid

import pytest
from sqlalchemy import text

from api import auth
from tests.conftest import owner
from tests.test_auth import PASSWORD, add, client, email, hotel, login, pin_login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_tasks_api import checkout, h, other_hotel, work  # noqa: F401 (fixture)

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


NO_CONTACT = dict.fromkeys(["phone", "address", "email", "check_in", "check_out", "messages_to"])


def test_hotel_settings(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    assert ad.get(f"{A}/hotel").json()["name"] == "Fake Hotel"
    assert ad.post(f"{A}/hotel", json=HOTEL | {"time_zone": "Mars/Base"}).json()["code"] == "BAD_TIME_ZONE"
    assert ad.post(f"{A}/hotel", json=HOTEL | {"photo_keep_days": 0}).status_code == 400
    assert ad.post(f"{A}/hotel", json=HOTEL).json() == HOTEL | NO_CONTACT
    assert ad.get(f"{A}/hotel").json() == HOTEL | NO_CONTACT | {"pms_connected": False, "lost_days": 30, "valuable_days": 90}
    assert audits(hotel["id"], "hotels") == [("hotel_changed", "user", True)]


def test_days_are_whole_numbers_from_1(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    for field in ("photo_keep_days", "lost_item_hold_days"):
        for bad in (0, -1, 1.5, 3651, "5", True):
            assert ad.post(f"{A}/hotel", json=HOTEL | {field: bad}).json()["code"] == "BAD_INPUT", (field, bad)
        for good in (1, 3650):
            assert ad.post(f"{A}/hotel", json=HOTEL | {field: good}).json()[field] == good
    assert ad.post(f"{A}/hotel", json=HOTEL | {"photo_keep_days": None}).json()["code"] == "BAD_INPUT"


def test_time_zones_have_a_country_and_an_offset(hotel):  # noqa: F811
    assert login(hotel["manager"]).get(f"{A}/zones").status_code == 403
    ad = login(hotel["admin"])
    zones = {z["zone"]: z for z in ad.get(f"{A}/zones").json()}
    assert zones["Asia/Kolkata"] == {"zone": "Asia/Kolkata", "country": "IN", "offset": "+05:30"}
    assert zones["UTC"]["offset"] == "+00:00" and len(zones) > 300 and "Factory" not in zones
    for bad in ("Factory", "localtime", "India", "asia", "", "../etc/passwd"):
        assert ad.post(f"{A}/hotel", json=HOTEL | {"time_zone": bad}).json()["code"] == "BAD_TIME_ZONE", bad
    for good in ("Europe/Berlin", "UTC"):
        assert ad.post(f"{A}/hotel", json=HOTEL | {"time_zone": good}).json()["time_zone"] == good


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


def test_only_one_admin(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    before = ad.get(f"{A}/users").json()
    new = {"display_name": "Second", "role": "admin", "email": f"a-{uuid.uuid4().hex[:8]}@example.test"}
    for path, body in (("", new), (f"/{hotel['manager']}", {"role": "admin"}), (f"/{hotel['manager']}", {"role": "admin", "is_active": False})):
        r = ad.post(f"{A}/users{path}", json=body)
        assert (r.status_code, r.json()["code"]) == (409, "ONE_ADMIN")
    assert ad.get(f"{A}/users").json() == before
    # An extra admin from before this rule: can be renamed and turned off; no other role, not on again.
    with owner().begin() as c:
        c.execute(text("UPDATE users SET role_id = (SELECT id FROM roles WHERE hotel_id = :h AND name = 'admin') WHERE id = :u"),
                  {"h": hotel["id"], "u": hotel["manager"]})  # fmt: skip
    u = f"{A}/users/{hotel['manager']}"
    assert ad.post(u, json={"display_name": "Old admin"}).status_code == 200
    assert ad.post(u, json={"is_active": False}).status_code == 200
    assert ad.post(u, json={"is_active": True}).json()["code"] == "ONE_ADMIN"
    assert ad.post(u, json={"role": "manager"}).json()["code"] == "ADMIN_ROLE"


def listed(ad, who):
    return next(x for x in ad.get(f"{A}/users").json() if x["id"] == str(who))


def test_your_own_account(hotel):  # noqa: F811
    ad, me = login(hotel["admin"]), hotel["admin"]
    was = listed(ad, me)
    for path, body in (("", {"is_active": False}), ("", {"is_active": True}), ("", {"role": "manager"}), ("", {"role": "admin"}),
                       ("", {"display_name": "X", "is_active": False}), ("/delete", {})):  # fmt: skip
        r = ad.post(f"{A}/users/{me}{path}", json=body)
        assert (r.status_code, r.json()["code"]) == (409, "NOT_YOURSELF"), (path, body)
    assert listed(ad, me) == was and was["you"] and [x["you"] for x in ad.get(f"{A}/users").json()].count(True) == 1
    assert ad.post(f"{A}/users/{me}", json={"display_name": "New Name"}).status_code == 200  # only the name
    assert listed(ad, me) | {"has_work": False} == was | {"display_name": "New Name"}


@pytest.mark.parametrize("path,body", [("", {"is_active": False}), ("/delete", {})])
def test_two_admins_at_the_same_moment_leave_one(hotel, path, body):  # noqa: F811
    with owner().begin() as c:  # an extra admin from before "one admin per hotel"
        c.execute(text("UPDATE users SET role_id = (SELECT id FROM roles WHERE hotel_id = :h AND name = 'admin') WHERE id = :u"),
                  {"h": hotel["id"], "u": hotel["manager"]})  # fmt: skip
    pair = [(login(hotel[a]), hotel[b]) for a, b in (("admin", "manager"), ("manager", "admin"))]
    said = []
    ask = lambda cl, other: said.append(cl.post(f"{A}/users/{other}{path}", json=body).status_code)  # noqa: E731
    both = [threading.Thread(target=ask, args=p) for p in pair]
    with owner().begin() as c:  # hold both at the lock, after their login was checked
        c.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"agent:#1:{hotel['id']}"})
        for t in both:
            t.start()
        for _ in range(100):
            if c.execute(text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted")).scalar() == 2:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("both requests should wait")
    for t in both:
        t.join()
    assert sorted(said) in ([200, 401], [204, 401])
    with owner().connect() as c:
        assert c.execute(text("SELECT count(*) FROM users u JOIN roles r ON r.id = u.role_id WHERE u.hotel_id = :h AND r.name = 'admin' "
                              "AND u.is_active"), {"h": hotel["id"]}).scalar() == 1  # fmt: skip


def test_two_admins_at_once_cannot_change_each_others_role(hotel):  # noqa: F811
    with owner().begin() as c:
        c.execute(text("UPDATE users SET role_id = (SELECT id FROM roles WHERE hotel_id = :h AND name = 'admin') WHERE id = :u"),
                  {"h": hotel["id"], "u": hotel["manager"]})  # fmt: skip
    said, gate = [], threading.Barrier(2)

    def ask(cl, other):
        gate.wait()
        said.append(cl.post(f"{A}/users/{other}", json={"role": "supervisor"}).json()["code"])

    both = [threading.Thread(target=ask, args=(login(hotel[a]), hotel[b])) for a, b in (("admin", "manager"), ("manager", "admin"))]
    for t in both:
        t.start()
    for t in both:
        t.join()
    assert said == ["ADMIN_ROLE", "ADMIN_ROLE"]
    assert [x["role"] for x in login(hotel["admin"]).get(f"{A}/users").json()].count("admin") == 2


def test_someone_with_work_cannot_be_deleted(h):  # noqa: F811
    ad = login(h["admin"])
    gone = lambda who: ad.post(f"{A}/users/{who}/delete", json={})  # noqa: E731
    assert [listed(ad, h[r])["has_work"] for r in ("staff", "maintenance", "supervisor", "front_desk")] == [False] * 4
    checkout(h, "102")  # the manager sends it, the cleaner gets the room, the front desk rushes it, the supervisor passes nothing yet
    login(h["front_desk"]).post(f"/api/v1/rooms/{h['102']}/rush", json={"reason": "vip_arrival"})
    ad.post(f"{A}/users/{h['maintenance']}", json={"display_name": "Fixer"})  # gives the fixture's user a worker row
    login(h["supervisor"]).post(f"/api/v1/rooms/{h['101']}/damage", json={"item": "leak"})
    work()  # the repair goes to maintenance
    for role in ("staff", "manager", "front_desk", "supervisor", "maintenance"):
        assert listed(ad, h[role])["has_work"] is True, role
        assert (gone(h[role]).status_code, gone(h[role]).json()["code"]) == (409, "HAS_WORK"), role
        assert ad.post(f"{A}/users/{h[role]}", json={"is_active": False}).status_code == 200  # turned off instead


@pytest.mark.parametrize("role", ["manager", "supervisor", "front_desk", "staff", "maintenance"])
def test_a_new_unused_user_can_be_deleted(hotel, role):  # noqa: F811
    ad = login(hotel["admin"])
    web = role in auth.WEB_ROLES
    new = ad.post(f"{A}/users", json={"display_name": "Mistake", "role": role, "email": f"m-{uuid.uuid4().hex[:8]}@example.test" if web else None}).json()
    enter = lambda cl: (cl.post("/api/v1/auth/login", json={"email": new["login"], "password": new["secret"]}) if web  # noqa: E731
                        else pin_login(cl, new["user_id"], new["secret"])).status_code  # fmt: skip
    phone = client()
    assert enter(phone) == 200  # logging in is not work
    assert listed(ad, new["user_id"])["has_work"] is False
    assert ad.post(f"{A}/users/{new['user_id']}/delete", json={}).status_code == 204
    assert phone.get("/api/v1/auth/me").status_code == 401 and enter(client()) == 401
    assert new["user_id"] not in [x["id"] for x in ad.get(f"{A}/users").json()]
    assert ad.post("/api/v1/auth/pin-reset", json={"user_id": new["user_id"], "new_pin": "135790"}).status_code == 404  # a new PIN does not bring them back


@pytest.mark.parametrize("role", ["manager", "staff"])
def test_turned_off_is_logged_out_on_every_device(hotel, role):  # noqa: F811
    ad, u = login(hotel["admin"]), hotel[role]
    enter = lambda: login(u) if role == "manager" else (cl := client(), pin_login(cl, u))[0]  # noqa: E731
    devices = [enter(), enter()]
    me = lambda: [cl.get("/api/v1/auth/me").status_code for cl in devices]  # noqa: E731
    assert me() == [200, 200]
    assert ad.post(f"{A}/users/{u}", json={"is_active": False}).status_code == 200
    assert me() == [401, 401]
    assert ad.post(f"{A}/users/{u}", json={"is_active": True}).status_code == 200
    assert me() == [401, 401]  # on again: a new login is needed


def test_delete_management(hotel):  # noqa: F811
    ad, sup, u = login(hotel["admin"]), login(hotel["supervisor"]), hotel["supervisor"]
    mail = email(u)
    gone = lambda who, cl=ad: cl.post(f"{A}/users/{who}/delete", json={}).status_code  # noqa: E731
    assert gone(u, login(hotel["manager"])) == 403 and gone(u, other_admin()) == 404
    assert gone(u) == 204
    assert sup.get("/api/v1/auth/me").status_code == 401  # logged out at once
    assert client().post("/api/v1/auth/login", json={"email": mail, "password": PASSWORD}).status_code == 401
    assert str(u) not in [x["id"] for x in ad.get(f"{A}/users").json()]
    assert gone(u) == 404 and ad.post(f"{A}/users/{u}", json={"is_active": True}).status_code == 404
    assert ad.post(f"{A}/users", json={"display_name": "Next", "role": "supervisor", "email": mail}).status_code == 201  # email is free
    with owner().connect() as c:  # the name stays for past records; the worker row is off
        assert c.execute(text("SELECT display_name FROM users WHERE id = :u"), {"u": u}).scalar()
        assert not c.execute(text("SELECT count(*) FROM staff WHERE user_id = :u AND is_active"), {"u": u}).scalar()
    assert "user_deleted" in [a[0] for a in audits(hotel["id"], "users")]


def test_rooms(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    r = ad.post(f"{A}/rooms", json={"number": " 301 ", "floor": 3, "room_type": "standard"}).json()
    assert (r["number"], r["room_type"]) == ("301", "standard")
    assert ad.post(f"{A}/rooms", json={"number": "301", "floor": 3, "room_type": "standard"}).json()["code"] == "ROOM_NUMBER_TAKEN"
    good = {"number": "304", "floor": 3, "room_type": "standard"}
    for bad in ({"number": ""}, {"number": "ugy"}, {"number": "30a"}, {"number": "0"}, {"number": "10000"}, {"number": "0101"}, {"number": "-1"},
                {"floor": 100}, {"floor": None}, {"floor": "3"}, {"floor": 1.5}, {"room_type": None}, {"floor": -1}, {"room_type": "suite"}, {"room_type": ""}):  # fmt: skip
        assert ad.post(f"{A}/rooms", json=good | bad).status_code == 400, bad
        assert ad.post(f"{A}/rooms/{r['id']}", json=good | bad).status_code == 400, bad
    ad.post(f"{A}/rooms", json={"number": "302", "floor": 3, "room_type": "standard"})
    assert ad.post(f"{A}/rooms/{r['id']}", json={"number": "302", "floor": 3, "room_type": "standard"}).json()["code"] == "ROOM_NUMBER_TAKEN"
    assert ad.post(f"{A}/rooms/{r['id']}", json={"number": "999", "floor": 25, "room_type": "deluxe"}).status_code == 200
    assert ad.post(f"{A}/rooms/{uuid.uuid4()}", json={"number": "9", "floor": 0, "room_type": "standard"}).status_code == 404
    rooms = ad.get(f"{A}/rooms").json()
    assert [(x["number"], x["room_type"], x["occupancy"], x["condition"]) for x in rooms] == [
        ("302", "standard", "vacant", "dirty"), ("999", "deluxe", "vacant", "dirty")]  # fmt: skip
    assert [a[0] for a in audits(hotel["id"], "rooms")] == ["room_added", "room_added", "room_changed"]
    # another hotel's admin cannot see or change this hotel's rooms or users (hotel wall)
    other = other_admin()
    assert other.post(f"{A}/rooms/{r['id']}", json={"number": "9", "floor": 0, "room_type": "standard"}).status_code == 404
    assert other.post(f"{A}/users/{hotel['staff']}", json={"is_active": False}).status_code == 404
    assert r["id"] not in [x["id"] for x in other.get(f"{A}/rooms").json()]


def test_rules_are_new_versions_and_checklist_is_read_only(hotel):  # noqa: F811
    ad = login(hotel["admin"])
    assert ad.get(f"{A}/rules").json() == {"version": 0, "rules": None}
    assert ad.post(f"{A}/rules", json={"R2": False, "R3": True}).json()["version"] == 1
    got = ad.post(f"{A}/rules", json={"R2": True, "R3": False}).json()
    assert got == {"version": 2, "rules": {"R1": True, "R4": True, "R5": True, "R6": True, "R2": True, "R3": False}}
    assert ad.get(f"{A}/rules").json() == got
    assert ad.post(f"{A}/rules", json={"R2": False, "R3": False, "R1": False}).json()["version"] == 3  # R1 ignored: always on
    assert ad.post(f"{A}/rules", json={"R3": False}).json()["version"] == 3  # nothing to change: no new version
    assert ad.get(f"{A}/rules").json()["rules"]["R1"] is True
    assert [a[0] for a in audits(hotel["id"], "readiness_rule_sets")] == ["rules_changed"] * 3
    assert [i["id"] for i in ad.get(f"{A}/checklist").json()][:2] == ["bed", "bathroom"]


WEAK = ("1234567890", "9876543210", "1111111111", "aaaaaaaaaa", "abcdefghij", "a111111111", "password123", "P@ssw0rd2026", "Qwertyuiop1!", "!!!!!!!!!!", " " * 12)


@pytest.mark.parametrize("pw", WEAK)
def test_a_weak_password_is_refused_at_sign_up(hotel, monkeypatch, pw):  # noqa: F811
    monkeypatch.setattr(auth, "NO_LOGIN", email(hotel["manager"]))
    ask = {"display_name": "New Person", "email": f"new-{uuid.uuid4().hex[:8]}@example.test", "password": pw}
    r = client().post("/api/v1/auth/signup", json=ask)
    assert (r.status_code, r.json()["code"]) == (400, "WEAK_PASSWORD")
    assert not any(u["waiting"] for u in login(hotel["admin"]).get(f"{A}/users").json())  # nothing was saved


def test_a_weak_new_password_is_refused_and_the_old_one_stays(hotel):  # noqa: F811
    cl, change = login(hotel["manager"]), "/api/v1/auth/password"
    for pw in WEAK:
        assert cl.post(change, json={"current": PASSWORD, "new": pw}).json()["code"] == "WEAK_PASSWORD"
    login(hotel["manager"])  # still the old password
    for pw in ("green-table-7", "correct horse battery", "Müller läuft 42"):
        auth.strong(pw)  # good ones pass


def test_the_same_password_is_no_new_password(hotel, capfd):  # noqa: F811
    change = "/api/v1/auth/password"
    for role in ("manager", "supervisor", "front_desk", "admin"):
        cl = login(hotel[role])
        r = cl.post(change, json={"current": PASSWORD, "new": PASSWORD})
        assert (r.status_code, r.json()["code"]) == (400, "SAME_PASSWORD")
        assert cl.get("/api/v1/auth/me").status_code == 200
        login(hotel[role])  # the old password still works
        # The current password comes first: a wrong one is the only thing it says.
        for new in ("not-my-password", "password123", PASSWORD):
            assert cl.post(change, json={"current": "not-my-password", "new": new}).json()["code"] == "WRONG_PASSWORD"
    good = login(hotel["manager"])
    assert good.post(change, json={"current": PASSWORD, "new": PASSWORD + "2"}).status_code == 204
    out = "".join(capfd.readouterr())
    assert PASSWORD not in out and "not-my-password" not in out


def test_signup_waits_for_the_admin(hotel, monkeypatch):  # noqa: F811
    monkeypatch.setattr(auth, "NO_LOGIN", email(hotel["manager"]))  # which hotel the sign-up page belongs to
    mail, pw = f"new-{uuid.uuid4().hex[:8]}@example.test", "my-own-password"
    ask = {"display_name": "New Person", "email": mail, "password": pw}
    enter = lambda: client().post("/api/v1/auth/login", json={"email": mail, "password": pw})  # noqa: E731
    up = lambda **k: client().post("/api/v1/auth/signup", json=ask | k)  # noqa: E731
    for bad in ({"password": "short"}, {"email": "no-at"}, {"display_name": " "}):
        assert up(**bad).status_code == 400
    first = up(role="admin", is_active=True)  # extra fields give nothing
    again = up(email=mail.upper(), password="another-password")
    assert (first.status_code, first.json()) == (again.status_code, again.json()) == (202, {"waiting": True})  # never says "taken"
    assert "set-cookie" not in first.headers and enter().status_code == 401

    ad = login(hotel["admin"])
    waiting = [u for u in ad.get(f"{A}/users").json() if u["waiting"]]
    assert [(u["display_name"], u["is_active"]) for u in waiting] == [("New Person", False)]
    u = f"{A}/users/{waiting[0]['id']}"
    assert login(hotel["manager"]).post(u, json={"is_active": True}).status_code == 403
    assert other_admin().post(u, json={"is_active": True}).status_code == 404
    assert ad.post(f"{u}/password").status_code == 404  # not before it is approved
    for no_role in ({"is_active": True}, {"role": "manager"}, {"display_name": "Other"}, {}):
        r = ad.post(u, json=no_role)
        assert (r.status_code, r.json()["code"]) == (400, "ROLE_NEEDED"), no_role
    assert ad.post(u, json={"role": "boss", "is_active": True}).status_code == 400
    assert ad.post(u, json={"role": "staff", "is_active": True}).json()["code"] == "ROLE_GROUP"
    assert [x["display_name"] for x in ad.get(f"{A}/users").json() if x["waiting"]] == ["New Person"]  # still waiting
    assert ad.post(u, json={"role": "admin", "is_active": True}).json()["code"] == "ONE_ADMIN" and enter().status_code == 401
    assert ad.post(u, json={"role": "supervisor", "is_active": True}).status_code == 200
    assert enter().json()["role"] == "supervisor"  # the second try did not change the password
    assert not any(x["waiting"] for x in ad.get(f"{A}/users").json())

    assert up(email="x" + mail).status_code == 202  # declined: off, no longer waiting, cannot log in
    no = next(x for x in ad.get(f"{A}/users").json() if x["waiting"])
    ad.post(f"{A}/users/{no['id']}", json={"is_active": False})
    assert not any(x["waiting"] for x in ad.get(f"{A}/users").json())
    assert client().post("/api/v1/auth/login", json={"email": "x" + mail, "password": pw}).status_code == 401

    assert up(email="z" + mail).status_code == 202  # Decline on the page: gone from both lists, and the email is free again
    no = next(x for x in ad.get(f"{A}/users").json() if x["waiting"])
    assert ad.post(f"{A}/users/{no['id']}/delete").status_code == 204
    assert no["id"] not in [x["id"] for x in ad.get(f"{A}/users").json()]
    assert client().post("/api/v1/auth/login", json={"email": "z" + mail, "password": pw}).status_code == 401
    assert up(email="z" + mail).status_code == 202
    assert [x["email"] for x in ad.get(f"{A}/users").json() if x["waiting"]] == ["z" + mail]

    monkeypatch.setattr(auth, "MAX_WAITING", 0)
    assert up(email="y" + mail).json()["code"] == "TOO_MANY"


def test_a_declined_sign_up_is_never_turned_on(hotel, monkeypatch):  # noqa: F811
    """Bug 90. old = declined before 0032: a saved role that nobody chose, and the audit line of that time."""
    monkeypatch.setattr(auth, "NO_LOGIN", email(hotel["manager"]))
    ad, by = login(hotel["admin"]), str(hotel["admin"])
    people = lambda: {x["display_name"]: x for x in ad.get(f"{A}/users").json()}  # noqa: E731
    mail = f"no-{uuid.uuid4().hex[:8]}@example.test"
    up = lambda n: client().post("/api/v1/auth/signup", json={"display_name": n, "email": n.lower() + mail, "password": "my-own-password"})  # noqa: E731
    assert up("New").status_code == up("Old").status_code == up("Fine").status_code == 202
    assert (people()["New"]["role"], people()["New"]["waiting"], people()["New"]["declined"]) == (None, True, False)
    with owner().begin() as c:
        assert c.execute(text("SELECT role_id FROM users WHERE id = :u"), {"u": people()["New"]["id"]}).scalar() is None  # nothing made up
        old = people()["Old"]["id"]
        c.execute(text("UPDATE users u SET role_id = r.id, updated_by = :by FROM roles r WHERE r.hotel_id = u.hotel_id AND r.name = 'front_desk' AND u.id = :u"),
                  {"u": old, "by": by})  # fmt: skip
        add(c, "audit_log", hotel_id=hotel["id"], actor_type="user", actor_id=by, action="user_changed", table_name="users", row_id=old,
            after='{"role": "front_desk", "is_active": false}')  # fmt: skip
    assert ad.post(f"{A}/users/{people()['New']['id']}", json={"is_active": False}).json() == {"role": None, "is_active": False}
    admin_name = next(x["display_name"] for x in people().values() if x["you"])
    for n in ("New", "Old"):
        p = people()[n]
        assert (p["declined"], p["waiting"], p["is_active"], p["role"], p["declined_by"]) == (True, False, False, None, admin_name) and p["declined_at"]
        for body in ({"is_active": True}, {"role": "front_desk", "is_active": True}, {"role": "manager"}, {"display_name": "X"}):
            r = ad.post(f"{A}/users/{p['id']}", json=body)
            assert (r.status_code, r.json()["code"]) == (409, "DECLINED"), body
        assert ad.post(f"{A}/users/{p['id']}/password").status_code == 404
        assert ad.post(f"{A}/users/{p['id']}/delete").status_code == 204  # the email is free again
        assert up(n).status_code == 202 and people()[n]["waiting"]
    fine = f"{A}/users/{people()['Fine']['id']}"  # approved, then off and on: a normal user
    assert ad.post(fine, json={"role": "supervisor", "is_active": True}).status_code == 200
    assert ad.post(fine, json={"is_active": False}).status_code == 200
    assert (people()["Fine"]["declined"], people()["Fine"]["role"]) == (False, "supervisor")
    assert ad.post(fine, json={"is_active": True}).status_code == 200


def test_rename_and_passwords(hotel):  # noqa: F811
    ad, desk = login(hotel["admin"]), login(hotel["front_desk"])
    assert ad.post(f"{A}/users/{hotel['staff']}", json={"display_name": "Better Name"}).json()["display_name"] == "Better Name"
    with owner().connect() as c:
        assert c.execute(text("SELECT display_name FROM staff WHERE user_id = :u"), {"u": hotel["staff"]}).scalar() == "Better Name"

    u = f"{A}/users/{hotel['front_desk']}/password"
    assert desk.post(u).status_code == 403 and other_admin().post(u).status_code == 404
    assert ad.post(f"{A}/users/{hotel['staff']}/password").status_code == 404  # phone users have a PIN
    assert ad.post(f"{A}/users/{hotel['admin']}/password").json()["code"] == "NOT_YOURSELF"
    new = ad.post(u).json()
    assert desk.get("/api/v1/auth/me").status_code == 401  # old logins end
    enter = lambda pw: client().post("/api/v1/auth/login", json={"email": new["login"], "password": pw}).status_code  # noqa: E731
    assert (enter(PASSWORD), enter(new["secret"])) == (401, 200)

    desk, other_device = client(), client()
    for cl in (desk, other_device):
        cl.post("/api/v1/auth/login", json={"email": new["login"], "password": new["secret"]})
    mine = lambda old, pw: desk.post("/api/v1/auth/password", json={"current": old, "new": pw})  # noqa: E731
    assert mine("wrong", "brand-new-password").json()["code"] == "WRONG_PASSWORD"
    assert mine(new["secret"], "short").status_code == 400
    assert mine(new["secret"], "brand-new-password").status_code == 204
    assert desk.get("/api/v1/auth/me").status_code == 200 and other_device.get("/api/v1/auth/me").status_code == 401
    assert enter("brand-new-password") == 200
    for _ in range(5):
        mine("wrong", "brand-new-password")
    assert mine("brand-new-password", "yet-another-password").json()["code"] == "LOGIN_LOCKED"
    with owner().connect() as c:
        assert c.execute(text("SELECT count(*) FROM audit_log WHERE after::text LIKE :s"), {"s": f"%{new['secret']}%"}).scalar() == 0


def test_rules_history(hotel):  # noqa: F811
    """Bug 70: newest first, 10 at a time, who and what; only the admin, and nobody can change or delete a line."""
    ad, path = login(hotel["admin"]), f"{A}/rules/history"
    assert ad.get(path).json() == {"more": False, "items": []}
    with owner().begin() as c:  # the first two versions came with the setup, not from a person
        for v, r2 in ((1, True), (2, False)):
            c.execute(text("INSERT INTO readiness_rule_sets (hotel_id, version, rules, created_by, updated_by) VALUES (:h, :v, CAST(:r AS jsonb), 'system:seed', 'system:seed')"),
                      {"h": hotel["id"], "v": v, "r": json.dumps(dict.fromkeys(("R1", "R2", "R3", "R4", "R5", "R6"), True) | {"R2": r2})})  # fmt: skip
    assert ad.post(f"{A}/rules", json={"R3": False}).json()["rules"]["R2"] is False  # the other rule stays as it is
    assert ad.post(f"{A}/rules", json={"R3": False}).json()["version"] == 3  # the same again: no second line
    ad.post(f"{A}/rules", json={"R3": True})
    got = ad.get(path).json()
    me = ad.get("/api/v1/auth/me").json()["display_name"]
    assert [(i["version"], i["who"], i["changes"]) for i in got["items"]] == [
        (4, me, [{"rule": "R3", "on": True}]), (3, me, [{"rule": "R3", "on": False}]), (2, None, [{"rule": "R2", "on": False}]), (1, None, [])]  # fmt: skip
    assert not got["more"] and all(i["at"] for i in got["items"])
    for i in range(8):
        ad.post(f"{A}/rules", json={"R2": i % 2 == 0})
    first, second = ad.get(path).json(), ad.get(f"{path}?page=2").json()
    assert ([i["version"] for i in first["items"]], first["more"]) == (list(range(12, 2, -1)), True)
    assert ([i["version"] for i in second["items"]], second["more"]) == ([2, 1], False)
    assert ad.get(f"{path}?page=0").status_code in (400, 422)
    for role in ("manager", "supervisor", "front_desk"):
        assert login(hotel[role]).get(path).status_code == 403
        assert login(hotel[role]).post(f"{A}/rules", json={"R3": False}).status_code == 403
    assert client().get(path).status_code == 401
    assert other_admin().get(path).json()["items"] == []  # hotel wall
    for call in (ad.delete, ad.put, ad.patch, ad.post):
        assert call(path).status_code == 405
