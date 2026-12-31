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
    (R2 photos off; tests/test_photos.py covers photos), and two occupied rooms (101 VIP, 102)."""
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
    tid = clean_once(h, "102")  # Finish with R2 off: no photos taken
    with owner().begin() as c:  # R2 (photos) switched on after Finish: no photos, so a passed room stays Not ready
        add_rules(c, h["id"], 2, ALL_ON)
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


def queue(h):
    return [(t["number"], t["priority"], t["priority_reason"], t["status"]) for t in cleaner(h).get(f"{API}/tasks/mine").json()]


def events(h, name):
    with hotel_tx(h["id"]) as c:
        return [tuple(r) for r in c.execute(text("SELECT payload->>'room_id', created_by FROM events_outbox WHERE hotel_id = :h AND event_name = :n "
                                                 "ORDER BY id"), {"h": h["id"], "n": name})]  # fmt: skip


@pytest.mark.parametrize("who", ["front_desk", "supervisor", "manager"])
def test_remove_rush_puts_the_room_back(h, who):
    checkout(h, "101")
    checkout(h, "102")
    at_hour(h, 14)
    assert arrive(h["front_desk"], h, "102", "18:00").status_code == 204
    work()
    before, room = queue(h), board(h, "manager")["102"]
    fd, cl = login(h["front_desk"]), login(h[who])
    url = f"{API}/rooms/{h['102']}/rush"
    assert cl.delete(url).json()["code"] == "NOT_RUSHED"
    for n in (1, 2):  # a rush can be added again after it was removed
        assert fd.post(url, json={"reason": "guest_waiting"}).status_code == 204
        assert fd.post(url, json={"reason": "guest_waiting"}).json()["code"] == "ALREADY_RUSHED"
        work()
        assert queue(h)[0][:3] == ("102", 0, "rush: guest waiting")
        assert cl.delete(url).status_code == 204
        assert cl.delete(url).json()["code"] == "NOT_RUSHED"  # a double click is one removal
        work()
        assert queue(h) == before  # place, reason and status
        assert board(h, "manager")["102"] | {"ready_in_minutes": 0} == room | {"ready_in_minutes": 0}  # cleaner, arrival time, status, not rushed
        assert events(h, "rush_requested") == [(str(h["102"]), str(h["front_desk"]))] * n
        assert events(h, "rush_removed") == [(str(h["102"]), str(h[who]))] * n


def test_remove_rush_of_a_started_room_keeps_it_started(h):
    checkout(h, "102")
    fd, url = login(h["front_desk"]), f"{API}/rooms/{h['102']}/rush"
    assert fd.post(url, json={"reason": "vip_arrival"}).status_code == 204
    work()
    me = cleaner(h)
    assert me.post(f"{API}/tasks/{me.get(f'{API}/tasks/mine').json()[0]['id']}/start").status_code == 204
    assert fd.delete(url).status_code == 204
    work()
    assert queue(h) == [("102", 2, "departure", "cleaning")]


def test_remove_rush_refusals(h):
    checkout(h, "102")
    url = f"{API}/rooms/{h['102']}/rush"
    assert login(h["front_desk"]).post(url, json={"reason": "vip_arrival"}).status_code == 204
    work()
    assert cleaner(h).delete(url).status_code == 403
    assert login(h["admin"]).delete(url).status_code == 403
    assert login(other_hotel()["manager"]).delete(url).status_code == 404
    assert client().delete(url).status_code == 401
    assert board(h)["102"]["rushed"] is True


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


def flags(who, h, n, flag, on):
    cl = who if not isinstance(who, uuid.UUID) else login(who)
    return cl.post(f"{API}/rooms/{h[n]}/flags", json={"flag": flag, "on": on})


def test_cleaner_marks_dnd_and_supervisor_clears_it(h):
    assert change(h["supervisor"], h, "102", "needs_cleaning").status_code == 204  # the guest stays: a stayover clean
    work()
    me = cleaner(h)
    (t,) = me.get(f"{API}/tasks/mine").json()
    one = me.get(f"{API}/tasks/{t['id']}").json()
    assert (one["room_id"], one["occupancy"]) == (str(h["102"]), "occupied")  # the phone posts flags with it; buttons only if occupied
    assert flags(me, h, "102", "dnd", True).status_code == 204
    assert flags(me, h, "102", "dnd", True).json()["code"] == "TRY_AGAIN"  # double click before the worker ran
    work()
    assert me.get(f"{API}/tasks/mine").json() == []  # off the cleaner's list, waiting
    assert task_status(h, "102") == "pending"
    board = {r["number"]: r for r in login(h["supervisor"]).get(f"{API}/rooms").json()["rooms"]}
    assert (board["102"]["dnd"], board["102"]["refused_service"]) == (True, False)
    assert flags(me, h, "102", "dnd", False).status_code == 404  # no longer the cleaner's room
    assert flags(h["supervisor"], h, "102", "dnd", True).json()["code"] == "WRONG_STATE"  # already on
    assert flags(h["supervisor"], h, "102", "dnd", False).status_code == 204
    work()
    assert [t["number"] for t in me.get(f"{API}/tasks/mine").json()] == ["102"]  # given out again


def test_flag_refusals(h):
    checkout(h, "101")  # vacant: no guest to disturb
    me = cleaner(h)
    assert flags(me, h, "101", "refused_service", True).json()["code"] == "WRONG_STATE"
    assert flags(me, h, "102", "dnd", True).status_code == 404  # not the cleaner's room
    assert flags(h["manager"], h, "102", "make_up_room", True).status_code == 400  # these two flags only
    assert flags(h["manager"], h, "102", "dnd", "yes please").status_code == 400
    assert flags(h["front_desk"], h, "102", "dnd", True).status_code == 403
    assert flags(h["manager"], h, "102", "dnd", False).json()["code"] == "WRONG_STATE"  # already off
    assert login(h["manager"]).post(f"{API}/rooms/{uuid.uuid4()}/flags", json={"flag": "dnd", "on": True}).status_code == 404
    assert flags(other_hotel()["supervisor"], h, "102", "dnd", True).status_code == 404
    assert flags(h["manager"], h, "102", "refused_service", True).status_code == 204


# ---- Step 2: late rooms by guest arrival time ----


def at_hour(h, hour):
    """Give the hotel a time zone where it is `hour` o'clock now (its shift moves to that day), so no test depends on the real clock."""
    with owner().begin() as c:
        now = c.execute(text("SELECT extract(hour FROM now() AT TIME ZONE 'UTC')::int")).scalar()
        east = (hour - now + 11) % 24 - 11  # -11 to 12 hours from UTC
        c.execute(text("UPDATE hotels SET time_zone = :z WHERE id = :h"), {"z": f"Etc/GMT{-east:+d}", "h": h["id"]})  # POSIX: the sign is turned round
        c.execute(text("UPDATE shifts SET shift_date = (SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h) WHERE hotel_id = :h"),
                  {"h": h["id"]})  # fmt: skip


def arrive(who, h, n, at, **extra):
    cl = who if not isinstance(who, uuid.UUID) else login(who)
    return cl.post(f"{API}/rooms/{h[n]}/arrival", json={"at": at} | extra)


def board(h, who="front_desk"):
    return {r["number"]: r for r in login(h[who]).get(f"{API}/rooms").json()["rooms"]}


def arrival_in(h, n, minutes):
    """Put an arrival time a set number of minutes from now, straight in the database (no clock races in tests)."""
    with owner().begin() as c:
        c.execute(text("UPDATE rooms SET arrival_at = now() + make_interval(mins => :m) WHERE id = :r"), {"m": minutes, "r": h[n]})


def hhmm(h, minutes):
    """The hotel's wall clock a set number of minutes from now, as "HH:MM" (what the front desk types)."""
    with hotel_tx(h["id"]) as c:
        return c.execute(text("SELECT to_char((now() AT TIME ZONE time_zone) + make_interval(mins => :m), 'HH24:MI') "
                              "FROM hotels WHERE id = :h"), {"m": minutes, "h": h["id"]}).scalar()  # fmt: skip


def saved_in_hours(h, n):
    """How many hours from now the saved arrival time is (negative = in the past)."""
    with hotel_tx(h["id"]) as c:
        return c.execute(text("SELECT extract(epoch FROM arrival_at - now()) / 3600 FROM rooms WHERE id = :r"),
                         {"r": h[n]}).scalar()  # fmt: skip


def test_front_desk_sets_and_clears_an_arrival_time(h):
    at_hour(h, 14)
    assert arrive(h["front_desk"], h, "102", hhmm(h, 90)).status_code == 204
    assert arrive(h["front_desk"], h, "102", "15:00").json()["code"] == "TRY_AGAIN"  # before the worker ran
    work()
    assert 1 < saved_in_hours(h, "102") < 1.6  # hotel time, today
    with hotel_tx(h["id"]) as c:
        assert "arrival_at=" in c.execute(text("SELECT reason FROM room_status_history WHERE room_id = :r "
                                               "ORDER BY created_at DESC LIMIT 1"), {"r": h["102"]}).scalar()  # fmt: skip
    assert arrive(h["supervisor"], h, "102", None).status_code == 204
    work()
    assert board(h)["102"]["arrival_at"] is None


def test_sooner_arrival_is_cleaned_first(h):
    with owner().begin() as c:
        h["103"] = add(c, "rooms", hotel_id=h["id"], number="103", floor=1, occupancy="occupied", condition="clean")
    checkout(h, "102")
    checkout(h, "103")
    me = cleaner(h)
    assert [t["number"] for t in me.get(f"{API}/tasks/mine").json()] == ["102", "103"]
    arrival_in(h, "103", 90)
    assert [t["number"] for t in me.get(f"{API}/tasks/mine").json()] == ["103", "102"]
    b = board(h)
    assert (b["103"]["ready_in_minutes"], b["102"]["ready_in_minutes"]) == (30, 60)


def test_late_flag_on_the_board(h):
    at_hour(h, 14)
    checkout(h, "102")  # one room in the queue: ready in about 30 minutes
    arrival_in(h, "102", 20)
    assert (board(h)["102"]["late"], board(h, "manager")["102"]["late"]) == (True, True)
    arrival_in(h, "102", 180)
    assert board(h)["102"]["late"] is False
    arrival_in(h, "101", 30)  # guest still in, no cleaning yet: no estimate, so late inside the hour
    assert board(h)["101"]["late"] is True
    arrival_in(h, "101", 120)
    assert board(h)["101"]["late"] is False
    arrival_in(h, "102", -13 * 60)  # yesterday's time: forgotten
    assert (board(h)["102"]["arrival_at"], board(h)["102"]["late"]) == (None, False)


def test_a_ready_room_is_never_late(h):
    tid = clean_once(h, "102")
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"
    arrival_in(h, "102", -5)  # the guest is already here
    assert board(h)["102"]["late"] is False


def test_arrival_refusals(h):
    assert arrive(cleaner(h), h, "102", "14:00").status_code == 403  # cleaners do not set arrivals
    for bad in ("25:00", "2pm", "14:30:00", "14:30+05:00", 1430):
        assert arrive(h["manager"], h, "102", bad).status_code == 400, bad
    assert login(h["manager"]).post(f"{API}/rooms/{uuid.uuid4()}/arrival", json={"at": "14:00"}).status_code == 404
    assert arrive(other_hotel()["supervisor"], h, "102", "14:00").status_code == 404


def test_needs_cleaning_with_the_guest_in_is_a_stayover(h):
    assert change(h["supervisor"], h, "101", "needs_cleaning").status_code == 204  # 101: guest still in
    work()
    me = cleaner(h)
    t = me.get(f"{API}/tasks/mine").json()[0]
    assert (t["number"], t["cleaning_type"]) == ("101", "stayover")  # reason stays "VIP" (101 is VIP); stay-over reason: test_priority
    assert me.get(f"{API}/tasks/{t['id']}").json()["cleaning_type"] == "stayover"


@pytest.mark.parametrize("hour,passed,today", [(14, "01:00", "18:00"), (14, "13:59", "15:00"), (23, "00:30", None), (0, None, "00:59")])
def test_a_time_that_has_passed_today_asks_first(h, hour, passed, today):
    checkout(h, "102")  # one room in the queue: ready in about 30 minutes
    at_hour(h, hour)
    if today:
        assert arrive(h["front_desk"], h, "102", today).status_code == 204
        work()
        assert (board(h)["102"]["arrival_time"], board(h)["102"]["arrival_day"]) == (today, 0)
    if passed:
        was = board(h)["102"]["arrival_at"]
        assert arrive(h["front_desk"], h, "102", passed).json()["code"] == "TIME_PASSED"
        work()
        assert board(h)["102"]["arrival_at"] == was  # nothing saved without the answer
        assert arrive(h["front_desk"], h, "102", passed, tomorrow=True).status_code == 204
        work()
        r = board(h)["102"]
        assert (r["arrival_time"], r["arrival_day"], r["late"]) == (passed, 1, False)  # 00:30 at 23:xx too: tomorrow is never late


def test_an_old_arrival_time_keeps_its_day(h):
    at_hour(h, 1)
    arrival_in(h, "102", -3 * 60)  # saved before the change: only shown, not changed
    r = board(h)["102"]
    assert (r["arrival_day"], r["late"]) == (-1, True)


def test_an_inspected_room_with_no_task_is_never_late(h):
    with hotel_tx(h["id"]) as c:
        change_room(c, h["id"], h["102"], "user", "test", "fake: inspected", condition="inspected")
    arrival_in(h, "102", 10)
    assert board(h)["102"]["task_status"] is None
    assert board(h)["102"]["late"] is False  # the screen shows it Ready, so never Late too


# ---- Step 2: damage report and repair done ----


def damage(cl, h, n, item="leak", **extra):
    cl = cl if not isinstance(cl, uuid.UUID) else login(cl)
    return cl.post(f"{API}/rooms/{h[n]}/damage", json={"item": item} | extra)


def fixer(h):
    cl = client()
    assert pin_login(cl, h["maintenance"]).status_code == 200
    return cl


def test_damage_takes_ready_away_and_repair_done_gives_a_new_cleaning(h):
    tid = clean_once(h, "101")
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "101") == "ready"
    assert damage(h["supervisor"], h, "101", "broken_furniture").status_code == 204
    assert damage(h["manager"], h, "101", "broken_furniture").json()["code"] == "ALREADY_REPORTED"  # same item, still open
    assert damage(fixer(h), h, "101", "electrical", blocks_room=False).status_code == 204  # a second, small one
    work()
    assert task_status(h, "101") == "not_ready"  # agent #4, rule R4
    fix = fixer(h)
    assert [(r["number"], r["item"], r["blocks_room"]) for r in fix.get(f"{API}/repairs").json()] == [
        ("101", "broken_furniture", True), ("101", "electrical", False)]  # fmt: skip
    assert fix.post(f"{API}/rooms/{h['101']}/repair-done").status_code == 403  # maintenance sends a photo (test_repairs_api.py)
    boss = login(h["manager"])
    assert boss.post(f"{API}/rooms/{h['101']}/repair-done").status_code == 204
    assert boss.post(f"{API}/rooms/{h['101']}/repair-done").json()["code"] == "WRONG_STATE"  # one Done closes the room's repairs
    work()
    assert fix.get(f"{API}/repairs").json() == []
    assert room(h, "101").condition == "dirty"
    assert [(t["number"], t["status"]) for t in cleaner(h).get(f"{API}/tasks/mine").json()] == [("101", "assigned")]
    tid = cleaner(h).get(f"{API}/tasks/mine").json()[0]["id"]
    me = cleaner(h)
    me.post(f"{API}/tasks/{tid}/start")
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True})
    work()
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "101") == "ready"  # again only after cleaning and Pass
    assert damage(h["manager"], h, "101", "broken_furniture").status_code == 204  # the old report is closed: a new one is fine


def test_damage_refusals(h):
    me = cleaner(h)
    assert damage(me, h, "102").status_code == 404  # not the cleaner's room
    checkout(h, "102")
    assert damage(me, h, "102", "stain_or_tear").status_code == 204  # the cleaner's own room
    assert damage(h["front_desk"], h, "102", "other").status_code == 403
    assert damage(h["manager"], h, "102", "the guest broke it").status_code == 400  # pick list only, no free text
    assert damage(h["manager"], h, "102", "other", note="x").status_code == 204  # unknown fields are dropped, never saved
    assert login(h["manager"]).post(f"{API}/rooms/{uuid.uuid4()}/damage", json={"item": "leak"}).status_code == 404
    assert damage(other_hotel()["supervisor"], h, "102").status_code == 404
    assert login(other_hotel()["manager"]).get(f"{API}/repairs").json() == []  # hotel walls
    assert login(h["front_desk"]).get(f"{API}/repairs").status_code == 403
    assert cleaner(h).get(f"{API}/repairs").status_code == 403
    assert login(h["supervisor"]).post(f"{API}/rooms/{h['102']}/repair-done").status_code == 403  # manager only
    assert login(h["manager"]).post(f"{API}/rooms/{h['101']}/repair-done").json()["code"] == "WRONG_STATE"  # no repair open
    with hotel_tx(h["id"]) as c:
        assert c.execute(text("SELECT payload->>'note' FROM events_outbox WHERE event_name = 'repair_requested'")).scalars().all() == [None, None]
    assert login(h["manager"]).post(f"{API}/rooms/{h['102']}/repair-done").status_code == 204  # the manager's Repair done button
