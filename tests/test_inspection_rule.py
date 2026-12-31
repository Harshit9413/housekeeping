"""Bug 23: no inspection while a guest is staying. "Clean, not checked" (to_inspect) is exactly the Rooms to inspect list. Fake data only."""

import pytest
from sqlalchemy import text

from db.rooms import change_room
from tests.conftest import owner
from tests.test_assign_api import load, task
from tests.test_auth import hotel, login  # noqa: F401 (fixture)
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
