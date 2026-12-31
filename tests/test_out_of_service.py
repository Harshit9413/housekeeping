"""Bugs 21 and 22: one rule for "Out of service" and one for "needs a cleaner", the same on every screen and the website. Fake data only."""

import uuid
from datetime import date, timedelta

from sqlalchemy import text

from db import hotel_tx
from tests.conftest import owner
from tests.test_assign_api import load, move, task, two  # noqa: F401 (fixture)
from tests.test_auth import add, client, hotel, login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_repairs_api import OK, finish, m, post  # noqa: F401 (fixture)
from tests.test_tasks_api import API, change, checkout, cleaner, damage, fixer, flags, h, other_hotel, room, work  # noqa: F401 (fixture)
from tests.test_website_api import book, free, rooms_of, site  # noqa: F401 (fixture)


def out(cl):
    """The rooms not for sale: the dashboard and Open repairs both count these rows of GET /rooms."""
    return [r["number"] for r in cl.get(f"{API}/rooms").json()["rooms"] if r["condition"].startswith("out_of")]


def dirty(h, number, **extra):  # noqa: F811
    """A dirty room without a cleaning task, as the admin's "Add room" used to make."""
    with owner().begin() as c:
        return add(c, "rooms", hotel_id=h["id"], number=number, **{"floor": 0} | extra)


def test_a_room_is_out_while_a_blocking_repair_is_open_and_keeps_its_cleaning_status(m):  # noqa: F811
    checkout(m, "101")  # Dirty, with a cleaner
    boss, fix = login(m["manager"]), fixer(m)
    assert out(boss) == []
    assert damage(m["manager"], m, "101", "light", blocks_room=False).status_code == 204
    assert out(boss) == []  # without the tick nothing changes
    for item in ("leak", "electrical"):
        assert damage(m["manager"], m, "101", item).status_code == 204
        for who in ("manager", "supervisor", "front_desk"):  # at once, no worker needed; two reports = one room
            assert out(login(m[who])) == ["101"]
    r = task(boss, "101")
    assert (r["condition"], r["cleaning"], r["needs_cleaner"]) == ("out_of_service", "dirty", False)
    assert boss.get(f"{API}/rooms").json()["counts"]["out_of_service"] == 1
    assert cleaner(m).get(f"{API}/tasks/mine").json()[0]["out"] is True
    assert room(m, "101").condition == "dirty"  # the saved status is not touched
    blocking = [j["id"] for j in boss.get(f"{API}/repairs").json() if j["blocks_room"]]
    for i, left in zip(blocking, (["101"], []), strict=True):  # one closed: still out; both closed: not any more
        assert post(boss, i, "assign", staff_id=str(m["fix1"])) == OK
        assert (post(fix, i, "start"), finish(fix, i)) == (OK, OK)
        assert out(boss) == left
    work()
    r = task(boss, "101")
    assert (r["condition"], r["cleaning"]) == ("dirty", "dirty")


def test_closed_by_hand_counts_too_and_only_once(h):  # noqa: F811
    boss = login(h["manager"])
    assert change(h["manager"], h, "101", "out_of_order").status_code == 204
    work()
    assert damage(h["manager"], h, "101").status_code == 204
    assert out(boss) == ["101"]
    r = task(boss, "101")
    assert (r["condition"], r["cleaning"]) == ("out_of_order", None)
    assert boss.post(f"{API}/rooms/{h['101']}/repair-done").status_code == 204
    work()
    assert out(boss) == ["101"]  # a person closed it, so a person opens it


def test_the_website_never_offers_a_room_that_is_out_and_bookings_stay_with_a_warning(site):  # noqa: F811
    rooms_of(site, ("901", {}), ("902", {}))
    assert book() == ["901"]
    boss = login(site["manager"])
    assert task(boss, "901")["booked"] == 0  # the room is fine: nothing to warn about
    one, other = task(boss, "901")["id"], task(boss, "902")["id"]
    for r in (one, other):
        assert boss.post(f"{API}/rooms/{r}/damage", json={"item": "leak"}).status_code == 204
    assert "deluxe" not in free().json()["totals"]
    assert book() == []  # the server gives it to nobody
    assert (task(boss, "901")["booked"], task(boss, "902")["booked"]) == (1, 0)
    with owner().begin() as c:  # not cancelled, not moved
        assert c.execute(text("SELECT count(*) FROM website_requests WHERE hotel_id = :h AND cancelled_at IS NULL AND :r = ANY(room_ids)"),
                         {"h": site["id"], "r": one}).scalar() == 1  # fmt: skip
        c.execute(text("UPDATE website_requests SET arrive = :a, leave = :b WHERE hotel_id = :h"),
                  {"h": site["id"], "a": date.today() - timedelta(9), "b": date.today() - timedelta(7)})  # fmt: skip
    assert task(boss, "901")["booked"] == 0  # a stay that is over needs nobody


def test_a_dirty_room_with_any_name_and_no_task_can_be_assigned(two):  # noqa: F811
    r = dirty(two, "gfxnb fnnn", room_type="cabin")
    sup = login(two["supervisor"])
    row = task(sup, "gfxnb fnnn")
    assert (row["needs_cleaner"], row["task_id"], row["condition"]) == (True, None, "dirty")
    give = lambda rooms, **x: sup.post(f"{API}/tasks/assign", json={"room_ids": [str(i) for i in rooms], "staff_id": str(two["second"])} | x)  # noqa: E731
    assert give([]).status_code == 400
    assert give([two["102"]]).json()["code"] == "CANNOT_MOVE"  # clean
    assert give([uuid.uuid4()]).status_code == 404
    assert login(other_hotel()["supervisor"]).post(f"{API}/tasks/assign", json={"room_ids": [str(r)], "staff_id": str(two["second"])}).status_code == 404
    assert give([r]).status_code == 204
    row = task(sup, "gfxnb fnnn")
    assert (row["needs_cleaner"], row["cleaner"], row["task_status"]) == (False, "Second", "assigned")
    assert load(sup)["Second"] == (1, 1)
    full = dirty(two, "Pool house")
    assert give([full]).json()["code"] == "CLEANER_FULL"
    with hotel_tx(two["id"]) as c:  # all or nothing: no task was left behind
        assert c.execute(text("SELECT count(*) FROM tasks WHERE room_id = :r"), {"r": full}).scalar() == 0


def test_who_needs_a_cleaner(two):  # noqa: F811
    sup = login(two["supervisor"])
    needs = lambda: [r["number"] for r in sup.get(f"{API}/rooms").json()["rooms"] if r["needs_cleaner"]]  # noqa: E731
    assert needs() == []  # 101 has a cleaner, 102 is clean
    r = dirty(two, "Annex")
    assert needs() == ["Annex"]
    assert sup.post(f"{API}/rooms/{r}/damage", json={"item": "leak"}).status_code == 204
    assert needs() == []  # Out of service
    body = {"room_ids": [str(r)], "staff_id": str(two["second"])}
    assert sup.post(f"{API}/tasks/assign", json=body).json()["code"] == "CANNOT_MOVE"
    assert login(two["manager"]).post(f"{API}/rooms/{r}/repair-done").status_code == 204
    assert needs() == ["Annex"]
    work()  # agents #2 and #1 make and give the task
    assert needs() == [] and task(sup, "Annex")["cleaner"]


def test_agent_1_leaves_a_waiting_room_alone_while_a_repair_blocks_it(two):  # noqa: F811
    r = dirty(two, "Annex")
    boss = login(two["manager"])
    with owner().begin() as c:
        add(c, "tasks", hotel_id=two["id"], room_id=r)
    assert boss.post(f"{API}/rooms/{r}/damage", json={"item": "leak"}).status_code == 204
    checkout(two, "102")  # agent #1 runs
    row = task(boss, "Annex")
    assert (row["condition"], row["cleaner"], row["task_status"]) == ("out_of_service", None, "pending")


def test_a_room_the_admin_adds_gets_a_cleaning_task(two):  # noqa: F811
    r = login(two["admin"]).post(f"{API}/admin/rooms", json={"number": "77", "floor": 0, "room_type": "standard"})
    assert r.status_code == 201
    work()
    row = task(login(two["supervisor"]), "77")
    assert (row["condition"], row["task_status"], row["cleaner"]) == ("dirty", "assigned", "Second")
    assert login(two["manager"]).post(f"{API}/rooms/{r.json()['id']}/damage", json={"item": "leak"}).status_code == 204
    shown = login(two["admin"]).get(f"{API}/admin/rooms").json()
    assert next(x["condition"] for x in shown if x["number"] == "77") == "out_of_service"
