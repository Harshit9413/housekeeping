"""The supervisor's assignment board: see the workload and move rooms between cleaners. Fake data only."""

import uuid

import pytest
from sqlalchemy import text

from db import hotel_tx
from db.rooms import change_room
from tests.conftest import owner
from tests.test_auth import add, client, hotel, login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_tasks_api import API, change, checkout, cleaner, flags, h, task_status, work  # noqa: F401 (fixture)


@pytest.fixture
def two(h):  # noqa: F811
    """Room 101 is with "Fake staff". "Second" joins the shift with room for one room; "Off" has no shift."""
    checkout(h, "101")
    with owner().begin() as c:
        h["second"], h["off"] = (add(c, "staff", hotel_id=h["id"], display_name=n, staff_kind="cleaner", max_credits_per_shift=1)
                                 for n in ("Second", "Off"))  # fmt: skip
        c.execute(text("INSERT INTO shifts (hotel_id, staff_id, shift_date, starts_at, ends_at, status, created_by, updated_by) "
                       "SELECT hotel_id, :s, shift_date, starts_at, ends_at, status, 'test', 'test' FROM shifts WHERE hotel_id = :h"),
                  {"h": h["id"], "s": h["second"]})  # fmt: skip
    return h


def load(cl):
    return {w["name"]: (w["rooms"], w["max_rooms"]) for w in cl.get(f"{API}/staff/workload").json()}


def task(cl, number):
    return next(r for r in cl.get(f"{API}/rooms").json()["rooms"] if r["number"] == number)


def move(cl, tasks, staff):
    return cl.post(f"{API}/tasks/assign", json={"task_ids": [str(t) for t in tasks], "staff_id": str(staff)})


@pytest.mark.parametrize("role", ["supervisor", "manager"])
def test_move_a_room(two, role):
    sup = login(two[role])
    assert load(sup) == {"Fake staff": (1, 8), "Second": (0, 1)}  # "Off" has no shift today
    t = task(sup, "101")
    assert t["cleaner"] == "Fake staff"
    for _ in range(2):  # the second time changes nothing
        assert move(sup, [t["task_id"]], two["second"]).status_code == 204
    work()
    assert task(sup, "101")["cleaner"] == "Second"
    assert load(sup) == {"Fake staff": (0, 8), "Second": (1, 1)}
    assert cleaner(two).get(f"{API}/tasks/mine").json() == []  # gone from the first cleaner's phone
    with hotel_tx(two["id"]) as c:
        ev = c.execute(text("SELECT created_by, payload FROM events_outbox WHERE event_name = 'task_moved'")).all()
    assert [(e.created_by, e.payload["to_staff_id"]) for e in ev] == [(str(two[role]), str(two["second"]))]


def test_never_over_the_limit_and_all_or_nothing(two):
    checkout(two, "102")
    sup = login(two["supervisor"])
    ids = [task(sup, n)["task_id"] for n in ("101", "102")]
    before = load(sup)
    assert move(sup, ids, two["second"]).json()["code"] == "CLEANER_FULL"
    assert load(sup) == before


def test_not_on_shift_started_or_held(two):
    sup = login(two["supervisor"])
    t = task(sup, "101")["task_id"]
    assert move(sup, [t], two["off"]).json()["code"] == "NOT_ON_SHIFT"
    # room 102 has a guest in it, so it can be put on Do Not Disturb
    assert change(two["supervisor"], two, "102", "needs_cleaning").status_code == 204
    work()
    held = task(sup, "102")["task_id"]
    assert flags(two["supervisor"], two, "102", "dnd", True).status_code == 204
    work()
    assert move(sup, [held], two["second"]).json()["code"] == "CANNOT_MOVE"
    assert cleaner(two).post(f"{API}/tasks/{t}/start").status_code == 204
    assert move(sup, [t], two["second"]).json()["code"] == "CANNOT_MOVE"
    assert task_status(two, "101") == "cleaning"


def test_room_busy_with_the_worker_says_try_again(two):
    """The worker may hold the task row and wait for agent #1's lock: waiting here too would be a deadlock."""
    sup = login(two["supervisor"])
    t = task(sup, "101")["task_id"]
    with owner().begin() as c:
        c.execute(text("SELECT 1 FROM tasks WHERE id = :t FOR UPDATE"), {"t": t})
        assert move(sup, [t], two["second"]).json()["code"] == "TRY_AGAIN"
    assert move(sup, [t], two["second"]).status_code == 204


@pytest.mark.parametrize("why", ["out_of_order", "green"])
def test_blocked_and_green_rooms_stay(two, why):
    sup = login(two["supervisor"])
    t = task(sup, "101")["task_id"]
    with hotel_tx(two["id"]) as c:  # not through the API: the worker has not run yet, so the task is still "assigned"
        if why == "green":
            c.execute(text("UPDATE rooms SET green_on = (SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h) "
                           "WHERE hotel_id = :h AND id = :r"), {"h": two["id"], "r": two["101"]})
        else:
            change_room(c, two["id"], two["101"], "user", "test", "fake: room out of order", condition="out_of_order")
    assert move(sup, [t], two["second"]).json()["code"] == "CANNOT_MOVE"


def test_walls(two):
    sup = login(two["supervisor"])
    t = task(sup, "101")["task_id"]
    for cl in (cleaner(two), login(two["front_desk"])):
        assert cl.get(f"{API}/staff/workload").status_code == 403
        assert move(cl, [t], two["second"]).status_code == 403
    desk = task(login(two["front_desk"]), "101")
    assert (desk["cleaner"], desk["staff_id"], desk["task_id"]) == (None, None, None)
    with owner().begin() as c:  # another hotel's cleaner
        other = add(c, "hotels", name="Other", time_zone="UTC")
        stranger = add(c, "staff", hotel_id=other, display_name="Stranger", staff_kind="cleaner")
    assert move(sup, [t], stranger).status_code == 404
    assert move(sup, [uuid.uuid4()], two["second"]).status_code == 404
    assert client().get(f"{API}/staff/workload").status_code == 401
