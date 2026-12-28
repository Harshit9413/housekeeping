"""Linen and laundry: restock → a cleaner collects dirty from a room → washed. Fake data only."""

import uuid

import pytest
from sqlalchemy import text

from tests.conftest import owner
from tests.test_auth import client, hotel, login  # noqa: F401 (fixture)
from tests.test_tasks_api import API, cleaner, h, other_hotel  # noqa: F401 (h is a fixture)

L = f"{API}/linens"


def room(hid):
    with owner().begin() as c:
        return str(c.execute(text("SELECT id FROM rooms WHERE hotel_id = :h LIMIT 1"), {"h": hid}).scalar_one())


def sheets(cl):
    row = next(r for r in cl.get(L).json() if r["linen_type"] == "sheets")
    return row["current_stock_clean"], row["current_stock_dirty"]


def moves(hid):
    with owner().begin() as c:
        return [tuple(r) for r in c.execute(
            text("SELECT direction, qty, room_id::text FROM laundry_movements WHERE hotel_id = :h ORDER BY created_at"), {"h": hid})]


def test_linen_goes_round(h):  # noqa: F811
    m, r = login(h["manager"]), room(h["id"])
    assert m.post(f"{L}/restock", json={"linen_type": "sheets", "qty": 5}).status_code == 204
    assert sheets(m) == (5, 0)
    assert cleaner(h).post(f"{L}/collect-dirty", json={"linen_type": "sheets", "qty": 3, "room_id": r}).status_code == 204
    assert sheets(m) == (2, 3)
    assert m.post(f"{L}/washed", json={"linen_type": "sheets", "qty": 2}).status_code == 204
    assert sheets(m) == (4, 1)
    assert moves(h["id"]) == [("restocked", 5, None), ("dirty_collected", 3, r), ("washed", 2, None)]


def test_a_new_hotel_sees_every_type_at_zero_and_what_it_needs(h):  # noqa: F811
    with owner().begin() as c:
        rooms = c.execute(text("SELECT count(*) FROM rooms WHERE hotel_id = :h"), {"h": h["id"]}).scalar_one()
    rows = login(h["manager"]).get(L).json()
    assert len(rows) == 7
    assert all((r["current_stock_clean"], r["current_stock_dirty"], r["needed"]) == (0, 0, rooms) for r in rows)


def test_dirty_linen_is_counted_even_when_clean_runs_out(h):  # noqa: F811
    """The dirty pieces are real: they must reach the laundry, or it can never wash and refill the clean stock."""
    m, cl, r = login(h["manager"]), cleaner(h), room(h["id"])
    m.post(f"{L}/restock", json={"linen_type": "sheets", "qty": 2})
    for left in ((0, 3), (0, 6)):  # 2 clean for 3 dirty, then none for 3 more
        assert cl.post(f"{L}/collect-dirty", json={"linen_type": "sheets", "qty": 3, "room_id": r}).status_code == 204
        assert sheets(m) == left
    assert m.post(f"{L}/washed", json={"linen_type": "sheets", "qty": 6}).status_code == 204
    assert sheets(m) == (6, 0)


def test_washing_more_than_is_dirty_changes_nothing(h):  # noqa: F811
    m = login(h["manager"])
    r = m.post(f"{L}/washed", json={"linen_type": "sheets", "qty": 1})
    assert (r.status_code, r.json()["code"]) == (409, "NOT_ENOUGH_DIRTY")
    assert sheets(m) == (0, 0) and moves(h["id"]) == []


def test_bad_input_and_another_hotels_room_are_refused(h):  # noqa: F811
    m, cl = login(h["manager"]), cleaner(h)
    m.post(f"{L}/restock", json={"linen_type": "sheets", "qty": 5})
    with owner().begin() as c:
        o = c.execute(text("SELECT hotel_id FROM users WHERE id = :u"), {"u": other_hotel()["manager"]}).scalar_one()
        theirs = str(c.execute(text("INSERT INTO rooms (hotel_id, number, floor, room_type, condition, created_by, updated_by) "
                                    "VALUES (:h, '901', 9, 'standard', 'dirty', 't', 't') RETURNING id"), {"h": o}).scalar_one())
    for bad, status in (("not-a-room", (400, 422)), (str(uuid.uuid4()), (404,)), (theirs, (404,))):
        body = {"linen_type": "sheets", "qty": 1, "room_id": bad}
        assert cl.post(f"{L}/collect-dirty", json=body).status_code in status
    assert sheets(m) == (5, 0)
    for qty in (0, -1, 201):
        assert m.post(f"{L}/restock", json={"linen_type": "sheets", "qty": qty}).status_code in (400, 422)


@pytest.mark.parametrize("path", ["washed", "restock"])
def test_a_cleaner_cannot_change_the_store(h, path):  # noqa: F811
    assert cleaner(h).post(f"{L}/{path}", json={"linen_type": "sheets", "qty": 1}).status_code == 403


def test_hotels_do_not_see_each_others_linen(h):  # noqa: F811
    login(h["manager"]).post(f"{L}/restock", json={"linen_type": "sheets", "qty": 5})
    assert sheets(login(other_hotel()["manager"])) == (0, 0)
