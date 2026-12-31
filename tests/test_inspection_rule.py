"""Bug 23: no inspection while a guest is staying. "Clean, not checked" (to_inspect) is exactly the Rooms to inspect list. Fake data only."""

import pytest
from sqlalchemy import text

from db.rooms import change_room
from tests.conftest import owner
from tests.test_assign_api import load, task
from tests.test_auth import client, hotel, login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_tasks_api import API, MUST, change, checkout, clean_once, cleaner, damage, h, room, task_status, waiting, work  # noqa: F401 (fixture)


def listed(h):  # noqa: F811
    """The rooms to inspect, after checking that the list and the board (Room board, Dashboard) say the same."""
    sup = login(h["supervisor"])
    numbers = sorted(n for n, _ in waiting(sup))
    for who in ("supervisor", "manager", "front_desk"):
        rooms = login(h[who]).get(f"{API}/rooms").json()["rooms"]
        assert sorted(r["number"] for r in rooms if r["to_inspect"]) == numbers, who
    return numbers


def occupied_by(h, occupancy):  # noqa: F811
    with owner().begin() as c:
        change_room(c, h["id"], h["102"], "user", "test", "test", occupancy=occupancy)


def stay_clean(h, n="102"):  # noqa: F811
    """The guest stays: the supervisor asks for a cleaning, the cleaner does it."""
    assert change(h["supervisor"], h, n, "needs_cleaning").status_code == 204
    work()
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    work()


@pytest.mark.parametrize("occupancy", ["occupied", "due_out"])
def test_a_clean_room_with_a_guest_is_not_inspected(h, occupancy):  # noqa: F811
    occupied_by(h, occupancy)
    assert listed(h) == []  # clean and never cleaned by us, like the demo rooms
    stay_clean(h)
    r = task(login(h["supervisor"]), "102")
    assert (r["condition"], r["task_status"], r["to_inspect"]) == ("clean", None, False)  # nothing is waiting
    assert listed(h) == []
    assert room(h, "102").condition == "clean"  # not marked as inspected


def test_a_stay_can_be_cleaned_every_day_and_does_not_fill_the_cleaner(h):  # noqa: F811
    before = load(login(h["supervisor"]))["Fake staff"][0]
    stay_clean(h)
    assert load(login(h["supervisor"]))["Fake staff"][0] == before + 1  # done today counts
    with owner().begin() as c:
        c.execute(text("UPDATE tasks SET updated_at = now() - interval '1 day' WHERE room_id = :r"), {"r": h["102"]})
    assert load(login(h["supervisor"]))["Fake staff"][0] == before  # a new day: that room is done
    stay_clean(h)  # and the next cleaning can be asked for
    assert listed(h) == []


@pytest.mark.parametrize("next_guest", ["vacant", "arrival_today"])
def test_after_the_guest_leaves_the_cleaned_room_is_inspected(h, next_guest):  # noqa: F811
    stay_clean(h)  # an earlier stay-over cleaning must not count
    tid = clean_once(h, "102")
    occupied_by(h, next_guest)
    sup = login(h["supervisor"])
    assert listed(h) == ["102"]
    assert sup.post(f"{API}/tasks/{tid}/fail").status_code == 204
    work()
    assert (listed(h), room(h, "102").condition, task_status(h, "102")) == ([], "dirty", "assigned")  # back to cleaning
    me = cleaner(h)
    me.post(f"{API}/tasks/{tid}/start")
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    assert listed(h) == []  # the worker has not saved Clean yet
    work()
    assert listed(h) == ["102"]
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert (listed(h), task_status(h, "102")) == ([], "ready")


def test_out_of_service_keeps_its_own_status_and_both_counts_match(h):  # noqa: F811
    clean_once(h, "101")
    assert listed(h) == ["101"]
    assert damage(h["manager"], h, "101").status_code == 204
    assert listed(h) == []
    assert task(login(h["supervisor"]), "101")["condition"] == "out_of_service"


def same_everywhere(h, n="101"):  # noqa: F811
    """Bug 65: what the status words are made of (ui.tsx `stage`) is the same for the Admin as for every other role."""
    got = {who: next(r for r in (x if who == "admin" else x["rooms"]) if r["number"] == n) for who in ("admin", "manager", "supervisor", "front_desk")
           for x in [login(h[who]).get(f"{API}/admin/rooms" if who == "admin" else f"{API}/rooms").json()]}  # fmt: skip
    facts = {who: (r["condition"], r["task_status"], r["to_inspect"], r["occupancy"]) for who, r in got.items()}
    assert len(set(facts.values())) == 1, facts
    return facts["admin"][:3]


def test_every_role_sees_the_same_status(h):  # noqa: F811
    assert same_everywhere(h) == ("clean", None, False)
    checkout(h, "101")
    assert same_everywhere(h) == ("dirty", "assigned", False)
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    me.post(f"{API}/tasks/{tid}/start")
    assert same_everywhere(h) == ("dirty", "cleaning", False)  # Being cleaned
    me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True})
    work()
    assert same_everywhere(h) == ("clean", "not_ready", True)  # Clean, not checked
    login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass")
    work()
    assert same_everywhere(h) == ("inspected", "ready", False)
    change(h["supervisor"], h, "101", "out_of_order")
    work()
    assert same_everywhere(h)[0] == "out_of_order"


def test_inspection_rule_off_and_on_again(h):  # noqa: F811
    """Bugs 67-69: a room already waiting keeps waiting; a room cleaned while the rule is off is Ready; after On again an inspection is needed."""
    ad, sup = login(h["admin"]), login(h["supervisor"])
    needed = lambda: sup.get(f"{API}/inspections/needed").json()["needed"]  # noqa: E731
    clean_once(h, "101")
    assert (listed(h), needed()) == (["101"], True)
    ad.post(f"{API}/admin/rules", json={"R3": False})
    work()
    assert (listed(h), task_status(h, "101"), needed()) == (["101"], "not_ready", False)
    clean_once(h, "102")
    assert (listed(h), task_status(h, "102")) == (["101"], "ready")
    tid = sup.get(f"{API}/inspections").json()[0]["id"]
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204  # the waiting room can still be passed
    work()
    assert (listed(h), task_status(h, "101")) == ([], "ready")
    ad.post(f"{API}/admin/rules", json={"R3": True})
    assert needed() and task_status(h, "102") == "ready"  # a Ready room stays Ready
    occupied_by(h, "occupied")
    clean_once(h, "102")
    assert (listed(h), task_status(h, "102")) == (["102"], "not_ready")
    assert client().get(f"{API}/inspections/needed").status_code == 401
    assert cleaner(h).get(f"{API}/inspections/needed").status_code == 403
