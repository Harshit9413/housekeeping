"""Minibar use: the cleaner records it at Finish, the front desk decides once (charged / not charged). Fake data only."""

from sqlalchemy import text

from tests.conftest import owner
from tests.test_auth import client, hotel, login  # noqa: F401 (fixture)
from tests.test_guest_requests_api import stayover_task
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_tasks_api import API, MUST, checkout, cleaner, h, other_hotel, work  # noqa: F401 (fixture)


def finish(h, minibar):
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    return me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True, "minibar": minibar})


def test_finish_saves_minibar_and_the_desk_decides_once(h):
    stayover_task(h, "102")
    assert finish(h, {"juice": 1}).status_code == 204
    work()
    checkout(h, "101")
    assert finish(h, {"water": 2, "beer": 1}).status_code == 204
    work()
    with owner().begin() as c:
        payload = c.execute(text("SELECT payload FROM events_outbox WHERE hotel_id = :h AND event_name = 'cleaning_done' "
                                 "ORDER BY created_at DESC LIMIT 1"), {"h": h["id"]}).scalar_one()  # fmt: skip
    assert (payload["cleaning_type"], payload["minibar_items"]) == ("departure", 3)

    desk = login(h["front_desk"])
    rows = desk.get(f"{API}/minibar").json()
    assert [(r["number"], r["cleaning_type"]) for r in rows][0][1] == "departure"  # guest already left: first
    assert sorted((r["number"], r["item"], r["qty"]) for r in rows) == [("101", "beer", 1), ("101", "water", 2), ("102", "juice", 1)]
    water = next(r["id"] for r in rows if r["item"] == "water")
    assert desk.post(f"{API}/minibar/{water}", json={"outcome": "charged"}).status_code == 204
    assert desk.post(f"{API}/minibar/{water}", json={"outcome": "waived"}).json()["code"] == "ALREADY_DONE"
    assert desk.post(f"{API}/minibar/{water}", json={"outcome": "free"}).status_code in (400, 422)
    assert len(login(h["manager"]).get(f"{API}/minibar").json()) == 2  # decided rows leave the list

    assert cleaner(h).get(f"{API}/minibar").status_code == 403
    other = login(other_hotel()["manager"])
    assert other.get(f"{API}/minibar").json() == []  # a manager of another hotel sees nothing of this one
    assert other.post(f"{API}/minibar/{rows[-1]['id']}", json={"outcome": "waived"}).status_code == 404


def test_finish_refuses_bad_minibar(h):
    checkout(h, "101")
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    for bad in ({"caviar": 1}, {"water": 0}, {"water": 21}, {"water": "lots"}):
        r = me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True, "minibar": bad})
        assert r.status_code in (400, 422), bad
    assert me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True}).status_code == 204  # none used
    with owner().begin() as c:
        assert c.execute(text("SELECT count(*) FROM minibar_uses WHERE hotel_id = :h"), {"h": h["id"]}).scalar_one() == 0


def test_rework_finish_does_not_charge_twice(h):
    checkout(h, "101")
    assert finish(h, {"water": 1}).status_code == 204
    work()
    with owner().begin() as c:
        tid = c.execute(text("SELECT task_id FROM minibar_uses WHERE hotel_id = :h"), {"h": h["id"]}).scalar_one()
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/fail").status_code == 204
    work()
    assert finish(h, {"water": 1, "beer": 1}).status_code == 204  # same water seen again, plus a new beer
    with owner().begin() as c:
        rows = c.execute(text("SELECT item, qty FROM minibar_uses WHERE hotel_id = :h ORDER BY item"), {"h": h["id"]}).all()
    assert [tuple(r) for r in rows] == [("beer", 1), ("water", 1)]
