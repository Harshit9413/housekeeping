"""P3-T20: the calls behind the cleaner phone (E-01, E-02), the supervisor list (S-03) and the manager rooms (M-01).

Full loop on real PostgreSQL: manager "Guest checked out" -> agents #2 #1 give the task -> cleaner Start, Finish
-> supervisor Pass -> agent #4 sets Ready. Fake data only.
"""

import pytest
from sqlalchemy import text

from api import auth
from db import hotel_tx
from db.jobs import run_one
from tests.conftest import owner
from tests.test_auth import PASSWORD, add, client, hotel, login, pin_login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_readiness_rules import ALL_ON, add_rules
from worker.orchestrator import route

API = "/api/v1"
MUST = ["bed", "bathroom", "towels", "floor", "bin"]


def work():
    while run_one({"event.route": route}):
        pass


@pytest.fixture
def h(hotel):  # noqa: F811
    """The test_auth hotel plus: the staff user as a cleaner with a shift today, readiness rules
    (R2 photos off: not gathered in the POC), and two occupied rooms (101 VIP, 102)."""
    with owner().begin() as c:
        s = add(c, "staff", hotel_id=hotel["id"], user_id=hotel["staff"], display_name="Fake staff", staff_kind="cleaner",
                max_credits_per_shift=8)  # fmt: skip
        c.execute(text("INSERT INTO shifts (hotel_id, staff_id, shift_date, starts_at, ends_at, status, created_by, updated_by) "
                       "VALUES (:h, :s, (SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h), "
                       "now(), now() + interval '8 hours', 'planned', 'test', 'test')"), {"h": hotel["id"], "s": s})  # fmt: skip
        for n, vip in (("101", True), ("102", False)):
            hotel[n] = add(c, "rooms", hotel_id=hotel["id"], number=n, floor=1, occupancy="occupied", condition="clean", vip=vip)
        add_rules(c, hotel["id"], 1, ALL_ON | {"R2": False})
    return hotel


def cleaner(h):
    cl = client()
    assert pin_login(cl, h["staff"]).status_code == 200
    return cl


def checkout(h, room):
    r = login(h["manager"]).post(f"{API}/rooms/{h[room]}/checkout")
    assert r.status_code == 204, r.text
    work()


def task_status(h, room):
    with hotel_tx(h["id"]) as c:
        return c.execute(text("SELECT status FROM tasks WHERE room_id = :r ORDER BY created_at DESC LIMIT 1"),
                         {"r": h[room]}).scalar()  # fmt: skip


def test_full_loop_checkout_to_ready(h):
    checkout(h, "101")
    me = cleaner(h)
    mine = me.get(f"{API}/tasks/mine").json()
    assert [(t["number"], t["status"], t["vip"], t["cleaning_type"]) for t in mine] == [("101", "assigned", True, "departure")]
    tid = mine[0]["id"]

    room = me.get(f"{API}/tasks/{tid}").json()
    assert [i["id"] for i in room["checklist"] if i["must"]] == MUST
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST}).json()["code"] == "WRONG_STEP"  # Start first
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 409  # only once
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST[:-1]}).json()["code"] == "CHECKLIST_OPEN"
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    work()
    assert me.get(f"{API}/tasks/mine").json() == []
    assert task_status(h, "101") == "not_ready"  # agent #4: waiting for inspection (R3)

    sup = login(h["supervisor"])
    waiting = sup.get(f"{API}/inspections").json()
    assert [(w["number"], w["cleaner"]) for w in waiting] == [("101", "Fake staff")]
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code in (404, 409)  # one inspection per cleaning
    work()
    assert task_status(h, "101") == "ready"  # set by agent #4 only

    rooms = login(h["manager"]).get(f"{API}/rooms").json()
    assert rooms["counts"] == {"inspected": 1, "clean": 1}
    assert [(r["number"], r["condition"], r["task_status"]) for r in rooms["rooms"]] == [("101", "inspected", "ready"), ("102", "clean", None)]  # the manager sees Ready (set by #4)


def test_fail_sends_room_back_to_same_cleaner(h):
    checkout(h, "102")
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    me.post(f"{API}/tasks/{tid}/start")
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True})
    work()
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/fail").status_code == 204
    work()
    assert [(t["id"], t["status"]) for t in me.get(f"{API}/tasks/mine").json()] == [(tid, "assigned")]  # rework
    me.post(f"{API}/tasks/{tid}/start")
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204  # new key
    work()
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"


def test_unticked_restock_keeps_room_not_ready(h):
    checkout(h, "102")
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    me.post(f"{API}/tasks/{tid}/start")
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST})
    work()
    sup = login(h["supervisor"])
    r = sup.post(f"{API}/tasks/{tid}/pass")  # ISS-044: Pass is refused, so the room cannot get stuck
    assert (r.status_code, r.json()["code"]) == (409, "RESTOCK_OPEN")
    assert [t["id"] for t in sup.get(f"{API}/inspections").json()] == [tid]  # still waiting
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204  # back to the cleaner to restock
    work()
    me.post(f"{API}/tasks/{tid}/start")
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    work()
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"


def test_newest_finish_decides_restock(h):
    checkout(h, "102")
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    me.post(f"{API}/tasks/{tid}/start")
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True})
    work()
    sup = login(h["supervisor"])
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204
    work()
    me.post(f"{API}/tasks/{tid}/start")
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST})  # second Finish: restock left unticked
    work()
    r = sup.post(f"{API}/tasks/{tid}/pass")  # the old ticked Finish must not count
    assert (r.status_code, r.json()["code"]) == (409, "RESTOCK_OPEN")
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204


def test_checkout_twice_and_bad_input(h):
    checkout(h, "101")
    m = login(h["manager"])
    assert m.post(f"{API}/rooms/{h['101']}/checkout").json()["code"] == "ALREADY_VACANT"
    assert m.post(f"{API}/rooms/not-a-uuid/checkout").status_code == 400
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    me.post(f"{API}/tasks/{tid}/start")
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST + ["oven"]}).status_code == 400


def other_hotel():
    """A second fake hotel with a manager and a supervisor."""
    with owner().begin() as c:
        o = add(c, "hotels", name="Other Fake Hotel", time_zone="Asia/Kolkata")
        out = {}
        for role in ("manager", "supervisor"):
            r = add(c, "roles", hotel_id=o, name=role)
            out[role] = add(c, "users", hotel_id=o, role_id=r, display_name=f"Other {role}",
                            email=f"other-{role}-{o.hex[:8]}@example.test", password_hash=auth.ph.hash(PASSWORD))  # fmt: skip
    return out


def test_roles_and_hotel_walls(h):
    checkout(h, "101")
    tid = cleaner(h).get(f"{API}/tasks/mine").json()[0]["id"]
    # wrong role
    assert login(h["front_desk"]).get(f"{API}/rooms").status_code == 403
    assert login(h["supervisor"]).post(f"{API}/rooms/{h['101']}/checkout").status_code == 403
    assert login(h["manager"]).post(f"{API}/tasks/{tid}/start").status_code == 403
    assert cleaner(h).post(f"{API}/tasks/{tid}/pass").status_code == 403  # a cleaner cannot pass own work
    assert client().get(f"{API}/tasks/mine").status_code == 401
    # another hotel's manager and supervisor see nothing of this hotel
    other = other_hotel()
    assert login(other["manager"]).post(f"{API}/rooms/{h['101']}/checkout").status_code == 404
    assert login(other["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 404
    assert h["101"] not in [r["id"] for r in login(other["manager"]).get(f"{API}/rooms").json()["rooms"]]


def test_cleaner_sees_only_own_tasks(h):
    checkout(h, "101")
    tid = cleaner(h).get(f"{API}/tasks/mine").json()[0]["id"]
    with owner().begin() as c:  # a second cleaner in the same hotel, with a login
        role = c.execute(text("SELECT role_id FROM users WHERE id = :u"), {"u": h["staff"]}).scalar_one()
        u2 = add(c, "users", hotel_id=h["id"], role_id=role, display_name="Fake staff 2", pin_hash=auth.ph.hash("4821"))
    cl = client()
    assert pin_login(cl, u2).status_code == 200
    assert cl.get(f"{API}/tasks/mine").json() == []
    assert cl.get(f"{API}/tasks/{tid}").status_code == 404
    assert cl.post(f"{API}/tasks/{tid}/start").status_code == 404
