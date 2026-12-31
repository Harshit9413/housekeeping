"""Readiness rules R2 (photos) and R3 (inspection), switched by the admin the way the page does it, then a real cleaning."""

import pytest

from db.photos import SLOTS
from tests.test_auth import hotel, login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_photos import COLOURS, finish, jpeg, put, started
from tests.test_tasks_api import API, h, task_status, work  # noqa: F401 (fixture)


def switch(h, r2, r3):  # noqa: F811
    assert login(h["admin"]).post(f"{API}/admin/rules", json={"R2": r2, "R3": r3}).status_code == 200


def board(h):  # noqa: F811
    room = next(r for r in login(h["manager"]).get(f"{API}/rooms").json()["rooms"] if r["number"] == "102")
    waiting = [t["number"] for t in login(h["supervisor"]).get(f"{API}/inspections").json()]
    return room["task_status"], waiting


def test_r2_on_needs_all_five_photos(h):  # noqa: F811
    switch(h, True, True)
    me, tid = started(h)
    assert me.get(f"{API}/tasks/{tid}").json()["photos_needed"] is True
    for s in SLOTS:
        r = finish(me, tid)
        assert (r.status_code, r.json()["code"]) == (409, "PHOTOS_MISSING")  # 0 to 4 photos
        assert put(me, tid, s, jpeg(colour=COLOURS[s])).status_code == 201
    assert finish(me, tid).status_code == 204


def test_r2_off_needs_no_photos(h):  # noqa: F811
    switch(h, False, True)
    me, tid = started(h)
    assert me.get(f"{API}/tasks/{tid}").json()["photos_needed"] is False
    assert finish(me, tid).status_code == 204


@pytest.mark.parametrize("r3,status,waiting", [(True, "not_ready", ["102"]), (False, "ready", [])])
def test_r3_decides_between_inspect_and_ready(h, r3, status, waiting):  # noqa: F811
    switch(h, False, r3)
    me, tid = started(h)
    assert finish(me, tid).status_code == 204
    work()
    assert board(h) == (status, waiting)


@pytest.mark.parametrize("r2,r3", [(True, False), (False, True)])
def test_the_switches_stay(h, r2, r3):  # noqa: F811
    switch(h, r2, r3)
    rules = login(h["admin"]).get(f"{API}/admin/rules").json()["rules"]  # a new login: nothing is remembered in the browser
    assert (rules["R2"], rules["R3"]) == (r2, r3)


def test_a_rule_changed_during_a_cleaning_counts_at_finish(h):  # noqa: F811
    switch(h, False, True)
    me, tid = started(h)
    switch(h, True, True)  # photos on while the cleaner is in the room: needed now
    assert finish(me, tid).json()["code"] == "PHOTOS_MISSING"
    switch(h, False, False)  # both off again: no photos, no inspection
    assert finish(me, tid).status_code == 204
    work()
    assert board(h) == ("ready", [])


def test_a_room_already_waiting_keeps_waiting_when_r3_goes_off(h):  # noqa: F811
    switch(h, False, True)
    me, tid = started(h)
    finish(me, tid)
    work()
    switch(h, False, False)
    work()
    assert board(h) == ("not_ready", ["102"])
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"
