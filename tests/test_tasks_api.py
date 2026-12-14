"""P3-T20: the calls behind the cleaner phone (E-01, E-02), the supervisor list (S-03) and the manager rooms (M-01).

Full loop on real PostgreSQL: manager "Guest checked out" -> agents #2 #1 give the task -> cleaner Start, Finish
-> supervisor Pass -> agent #4 sets Ready. Fake data only.
"""

import uuid

import pytest
from sqlalchemy import text

from api import auth
from db import hotel_tx
from db.jobs import run_one
from db.rooms import change_room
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
    assert me.get(f"{API}/tasks/mine/done").json() == {"done": 0}

    room = me.get(f"{API}/tasks/{tid}").json()
    assert [i["id"] for i in room["checklist"] if i["must"]] == MUST
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST}).json()["code"] == "WRONG_STEP"  # Start first
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 409  # only once
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST[:-1]}).json()["code"] == "CHECKLIST_OPEN"
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    work()
    assert me.get(f"{API}/tasks/mine").json() == []
    assert me.get(f"{API}/tasks/mine/done").json() == {"done": 1}  # "1 of 1 rooms done today"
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
    assert me.get(f"{API}/tasks/mine/done").json() == {"done": 0}  # a failed room is open again, not done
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
                            email=f"other-{role}-{o.hex[-12:]}@example.test", password_hash=auth.ph.hash(PASSWORD))  # fmt: skip
    return out


def test_roles_and_hotel_walls(h):
    checkout(h, "101")
    tid = cleaner(h).get(f"{API}/tasks/mine").json()[0]["id"]
    # wrong role (the front desk may see the board since P3-T22, D-033; never start or pass work)
    assert login(h["front_desk"]).post(f"{API}/rooms/{h['101']}/checkout").status_code == 403
    assert cleaner(h).get(f"{API}/rooms").status_code == 403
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
        u2 = add(c, "users", hotel_id=h["id"], role_id=role, display_name="Fake staff 2", pin_hash=auth.ph.hash("482193"))
    cl = client()
    assert pin_login(cl, u2).status_code == 200
    assert cl.get(f"{API}/tasks/mine").json() == []
    assert cl.get(f"{API}/tasks/{tid}").status_code == 404
    assert cl.post(f"{API}/tasks/{tid}/start").status_code == 404


# ---- ISS-046: Fail after Pass or Ready, only the newest task, one Pass or Fail per cleaning ----


def clean_once(h, room):
    """Checkout, then the cleaner does Start and Finish (restock ticked). Returns the task id."""
    checkout(h, room)
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    me.post(f"{API}/tasks/{tid}/start")
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    work()
    return tid


def waiting(sup):
    return [(w["number"], w["passed"]) for w in sup.get(f"{API}/inspections").json()]


def test_fail_is_the_way_out_after_not_ready_and_after_ready(h):
    with owner().begin() as c:  # R2 (photos) on: never gathered in the POC, so a passed room stays Not ready
        add_rules(c, h["id"], 2, ALL_ON)
    tid = clean_once(h, "102")
    sup, me = login(h["supervisor"]), cleaner(h)
    assert waiting(sup) == [("102", False)]
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "not_ready"  # R2 failed
    assert waiting(sup) == [("102", True)]  # still listed: passed, but not Ready
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 404  # only Fail is left
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204
    assert sup.post(f"{API}/tasks/{tid}/fail").json()["code"] == "ALREADY_INSPECTED"  # one Fail per cleaning
    work()
    assert [(t["id"], t["status"]) for t in me.get(f"{API}/tasks/mine").json()] == [(tid, "assigned")]  # same cleaner
    with owner().begin() as c:  # R2 off again
        add_rules(c, h["id"], 3, ALL_ON | {"R2": False})
    me.post(f"{API}/tasks/{tid}/start")
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True})
    work()
    assert waiting(sup) == [("102", False)]
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"
    assert waiting(sup) == []
    # Only this hotel's supervisor or manager may Fail a Ready room (security review S-1).
    other = other_hotel()
    for cl in (login(other["supervisor"]), login(other["manager"]), login(h["front_desk"])):
        assert cl.post(f"{API}/tasks/{tid}/fail").status_code in (403, 404)
    for role in ("staff", "maintenance"):
        cl = client()
        pin_login(cl, h[role])
        assert cl.post(f"{API}/tasks/{tid}/fail").status_code == 403
    assert task_status(h, "102") == "ready"
    # D-026 F-2: a Fail after Ready takes Ready away and sends the room back.
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204
    work()
    assert task_status(h, "102") == "assigned"
    assert [t["id"] for t in me.get(f"{API}/tasks/mine").json()] == [tid]
    assert waiting(sup) == []  # dirty again: off S-03 until the next Finish


def test_fail_refused_on_an_old_task(h):
    old = clean_once(h, "101")
    sup = login(h["supervisor"])
    sup.post(f"{API}/tasks/{old}/pass")
    work()
    assert task_status(h, "101") == "ready"
    with owner().begin() as c:  # a new guest stays, then checks out: a new task for the same room
        change_room(c, h["id"], h["101"], "user", "test", "fake: new guest", occupancy="occupied")
    new = clean_once(h, "101")
    assert new != old
    assert sup.post(f"{API}/tasks/{old}/fail").status_code == 404  # only the room's newest task
    assert sup.post(f"{API}/tasks/{new}/fail").status_code == 204


def test_pass_and_fail_on_the_same_cleaning_before_the_worker(h):
    """Only one of Pass and Fail counts while the room is still Clean; else agent #4 could take the reworked task away."""
    tid = clean_once(h, "102")
    sup = login(h["supervisor"])
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204
    assert sup.post(f"{API}/tasks/{tid}/pass").json()["code"] == "ALREADY_INSPECTED"
    work()
    assert task_status(h, "102") == "assigned"  # back to the cleaner, not taken away
    tid = clean_once(h, "101")
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    assert sup.post(f"{API}/tasks/{tid}/fail").json()["code"] == "ALREADY_INSPECTED"
    work()
    assert task_status(h, "101") == "ready"


# ---- P3-T22: front desk board and "Rush this room" ----


def test_front_desk_board_hides_cleaners_and_shows_ready_time(h):
    checkout(h, "101")
    checkout(h, "102")
    board = {r["number"]: r for r in login(h["front_desk"]).get(f"{API}/rooms").json()["rooms"]}
    assert [(board[n]["cleaner"], board[n]["ready_in_minutes"]) for n in ("101", "102")] == [(None, 30), (None, 60)]
    assert login(h["manager"]).get(f"{API}/rooms").json()["rooms"][0]["cleaner"] == "Fake staff"


def test_rush_puts_the_room_first_once(h):
    checkout(h, "101")  # VIP: first
    checkout(h, "102")
    fd = login(h["front_desk"])
    assert [t["number"] for t in cleaner(h).get(f"{API}/tasks/mine").json()] == ["101", "102"]
    assert fd.post(f"{API}/rooms/{h['102']}/rush", json={"reason": "guest name"}).status_code == 400  # pick list only
    assert fd.post(f"{API}/rooms/{h['102']}/rush", json={"reason": "early_arrival"}).status_code == 204
    assert fd.post(f"{API}/rooms/{h['102']}/rush", json={"reason": "early_arrival"}).json()["code"] == "ALREADY_RUSHED"
    work()
    assert [t["number"] for t in cleaner(h).get(f"{API}/tasks/mine").json()] == ["102", "101"]
    board = {r["number"]: r for r in fd.get(f"{API}/rooms").json()["rooms"]}
    assert (board["102"]["rushed"], board["102"]["ready_in_minutes"], board["101"]["rushed"]) == (True, 30, False)


def test_rush_stays_after_a_second_checkout(h):
    checkout(h, "101")
    checkout(h, "102")
    assert login(h["front_desk"]).post(f"{API}/rooms/{h['102']}/rush", json={"reason": "guest_waiting"}).status_code == 204
    work()
    with owner().begin() as c:  # a new guest comes and goes before the room is cleaned: agent #2 runs again
        change_room(c, h["id"], h["102"], "user", "test", "fake: new guest", occupancy="occupied")
    checkout(h, "102")
    assert [t["number"] for t in cleaner(h).get(f"{API}/tasks/mine").json()] == ["102", "101"]


def test_turning_off_a_cleaner_gives_their_rooms_to_another(h):
    checkout(h, "101")
    checkout(h, "102")
    me = cleaner(h)
    started = me.get(f"{API}/tasks/mine").json()[1]["id"]  # room 102: started, not finished
    assert me.post(f"{API}/tasks/{started}/start").status_code == 204
    work()
    ad = login(h["admin"])
    new = ad.post(f"{API}/admin/users", json={"display_name": "Second cleaner", "role": "staff"}).json()
    assert ad.post(f"{API}/admin/users/{h['staff']}", json={"is_active": False}).status_code == 200
    work()
    cl = client()
    assert pin_login(cl, new["user_id"], new["secret"]).status_code == 200
    assert [(t["number"], t["status"]) for t in cl.get(f"{API}/tasks/mine").json()] == [("101", "assigned"), ("102", "assigned")]


def test_a_cleaner_moved_to_maintenance_gives_their_rooms_to_another(h):
    checkout(h, "101")
    work()
    ad = login(h["admin"])
    new = ad.post(f"{API}/admin/users", json={"display_name": "Second cleaner", "role": "staff"}).json()
    assert ad.post(f"{API}/admin/users/{h['staff']}", json={"role": "maintenance"}).status_code == 200
    work()
    cl = client()
    assert pin_login(cl, new["user_id"], new["secret"]).status_code == 200
    assert [(t["number"], t["status"]) for t in cl.get(f"{API}/tasks/mine").json()] == [("101", "assigned")]


def test_rush_refusals(h):
    fd = login(h["front_desk"])
    assert fd.post(f"{API}/rooms/{h['101']}/rush", json={"reason": "vip_arrival"}).json()["code"] == "NOTHING_TO_RUSH"
    assert fd.post(f"{API}/rooms/{uuid.uuid4()}/rush", json={"reason": "vip_arrival"}).status_code == 404
    assert cleaner(h).post(f"{API}/rooms/{h['101']}/rush", json={"reason": "vip_arrival"}).status_code == 403
    checkout(h, "101")
    assert login(other_hotel()["manager"]).post(f"{API}/rooms/{h['101']}/rush", json={"reason": "vip_arrival"}).status_code == 404


def room(h, n):
    with hotel_tx(h["id"]) as c:
        return c.execute(text("SELECT occupancy, condition FROM rooms WHERE id = :r"), {"r": h[n]}).one()


def change(who, h, n, action):
    return login(who).post(f"{API}/rooms/{h[n]}/change", json={"action": action})


def test_room_change_out_of_order_takes_ready_away_and_back_in_service_gives_a_task(h):
    tid = clean_once(h, "101")
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "101") == "ready"
    assert change(h["supervisor"], h, "101", "out_of_order").status_code == 204
    work()
    assert tuple(room(h, "101")) == ("vacant", "out_of_order") and task_status(h, "101") == "not_ready"  # R5, by agent #4
    with hotel_tx(h["id"]) as c:  # every change goes to history, linked to the event (who pressed it)
        assert c.execute(text("SELECT to_condition, reason FROM room_status_history WHERE room_id = :r ORDER BY id DESC LIMIT 1"),
                         {"r": h["101"]}).one() == ("out_of_order", "room_out_of_order event")  # fmt: skip
    assert change(h["manager"], h, "101", "out_of_order").json()["code"] == "WRONG_STATE"  # already
    assert change(h["manager"], h, "101", "needs_cleaning").json()["code"] == "WRONG_STATE"  # blocked: lift it first
    assert change(h["manager"], h, "101", "out_of_service").status_code == 204  # switch the kind of block
    work()
    assert room(h, "101").condition == "out_of_service"
    assert change(h["supervisor"], h, "101", "back_in_service").status_code == 204
    work()
    assert tuple(room(h, "101")) == ("vacant", "dirty")
    assert cleaner(h).get(f"{API}/tasks/mine").json()[0]["number"] == "101"  # #2 and #1: a cleaning task, given out
    assert change(h["supervisor"], h, "101", "back_in_service").json()["code"] == "WRONG_STATE"


def test_room_change_needs_cleaning_and_refusals(h):
    assert change(h["supervisor"], h, "102", "needs_cleaning").status_code == 204  # clean, no open task
    assert change(h["supervisor"], h, "102", "needs_cleaning").json()["code"] == "TRY_AGAIN"  # double click
    work()
    assert tuple(room(h, "102")) == ("occupied", "dirty")  # occupancy is the PMS's: never written
    assert task_status(h, "102") == "assigned"
    assert change(h["supervisor"], h, "102", "needs_cleaning").json()["code"] == "WRONG_STATE"  # already has a task
    for bad in ("ready", "inspected", "clean", "dirty", "vacant"):  # no button or endpoint can set Ready (only agent #4)
        assert change(h["manager"], h, "101", bad).status_code == 400
    assert change(h["front_desk"], h, "101", "out_of_order").status_code == 403
    assert cleaner(h).post(f"{API}/rooms/{h['101']}/change", json={"action": "out_of_order"}).status_code == 403
    assert login(h["manager"]).post(f"{API}/rooms/{uuid.uuid4()}/change", json={"action": "out_of_order"}).status_code == 404
    assert change(other_hotel()["supervisor"], h, "101", "out_of_order").status_code == 404
    assert room(h, "101").condition == "clean"
