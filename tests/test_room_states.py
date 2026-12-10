"""P2-T08: room occupancy, condition, flags and the add-only room_status_history (simple POC).

Fake data only. owner() adds hotels and rooms; app code runs as hk_app inside hotel_tx(), so the hotel wall is in force.
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, NoResultFound

from db import hotel_tx
from db.events import add_event
from db.rooms import change_room
from tests.conftest import owner

FLAGS = ("dnd", "refused_service", "make_up_room", "late_checkout", "early_arrival", "vip")


@pytest.fixture
def hotels():
    """Two fresh fake hotels, each with room 101: ((a, room_a), (b, room_b))."""
    out = []
    with owner().begin() as c:
        for n in ("Fake Rooms Hotel A", "Fake Rooms Hotel B"):
            h = c.execute(text("INSERT INTO hotels (name, time_zone, created_by, updated_by) "
                               "VALUES (:n, 'Asia/Kolkata', 'test', 'test') RETURNING id"), {"n": n}).scalar_one()
            r = c.execute(text("INSERT INTO rooms (hotel_id, number, floor, created_by, updated_by) "
                               "VALUES (:h, '101', 1, 'test', 'test') RETURNING id"), {"h": h}).scalar_one()
            out.append((h, r))
    return out  # fmt: skip


def room(c, room_id):
    cols = ", ".join(("occupancy", "condition", *FLAGS, "version", "updated_by"))
    return c.execute(text(f"SELECT {cols} FROM rooms WHERE id = :r"), {"r": room_id}).one()._asdict()


def history(c):
    return c.execute(text("SELECT from_condition, to_condition, from_occupancy, to_occupancy, changed_by_type, "
                          "changed_by, reason, event_id FROM room_status_history ORDER BY id")).all()  # fmt: skip


def test_new_room_is_vacant_dirty_with_no_flags(hotels):
    (a, r), _ = hotels
    with hotel_tx(a) as c:
        got = room(c, r)
    assert (got["occupancy"], got["condition"]) == ("vacant", "dirty")
    assert not any(got[f] for f in FLAGS)


@pytest.mark.parametrize("col, value", [("occupancy", "sleeping"), ("condition", "sparkly"), ("condition", "ready")])
def test_bad_value_is_refused(hotels, col, value):
    """'ready' is not a condition: only agent #4 decides Ready (P2-T13)."""
    (a, r), _ = hotels
    with pytest.raises(DBAPIError, match=f"ck_rooms_{col}"), hotel_tx(a) as c:
        c.execute(text(f"UPDATE rooms SET {col} = :v WHERE id = :r"), {"v": value, "r": r})


def test_change_saves_room_and_one_history_row(hotels):
    (a, r), _ = hotels
    with hotel_tx(a) as c:
        add_event(c, a, "pms.checkout", "checkout-101", {}, by="test")
        ev = c.execute(text("SELECT id FROM events_outbox")).scalar_one()
        change_room(c, a, r, "pms", "pms:mock", "guest checked out", ev, occupancy="vacant", condition="dirty")
        change_room(c, a, r, "user", "user:test", "cleaned", condition="clean")
    with hotel_tx(a) as c:
        got = room(c, r)
        assert (got["condition"], got["version"], got["updated_by"]) == ("clean", 3, "user:test")
        assert history(c) == [
            ("dirty", "dirty", "vacant", "vacant", "pms", "pms:mock", "guest checked out", ev),
            ("dirty", "clean", "vacant", "vacant", "user", "user:test", "cleaned", None),
        ]


def test_flag_change_is_saved_with_a_history_row(hotels):
    (a, r), _ = hotels
    with hotel_tx(a) as c:
        change_room(c, a, r, "user", "user:test", "DND on", dnd=True)
    with hotel_tx(a) as c:
        assert room(c, r)["dnd"] is True
        # The flag and its new value are added to the reason, so the history shows what changed.
        assert history(c) == [("dirty", "dirty", "vacant", "vacant", "user", "user:test", "DND on [dnd=True]", None)]


def test_undone_step_saves_nothing(hotels):
    (a, r), _ = hotels
    with pytest.raises(RuntimeError), hotel_tx(a) as c:
        change_room(c, a, r, "user", "user:test", "cleaned", condition="clean")
        raise RuntimeError("the rest of the step failed")
    with hotel_tx(a) as c:
        assert (room(c, r)["condition"], room(c, r)["version"]) == ("dirty", 1)
        assert history(c) == []


@pytest.mark.parametrize("by_type, by, reason, check", [("user", "user:test", " ", "ck_room_status_history_not_empty"),
                                                         ("user", "   ", "x", "ck_room_status_history_not_empty"),
                                                         ("robot", "user:test", "x", "ck_room_status_history_changed_by_type")])
def test_bad_who_or_empty_reason_is_refused(hotels, by_type, by, reason, check):
    (a, r), _ = hotels
    with pytest.raises(DBAPIError, match=check), hotel_tx(a) as c:
        change_room(c, a, r, by_type, by, reason, condition="clean")
    with hotel_tx(a) as c:
        assert room(c, r)["condition"] == "dirty"  # the room change was undone with it


@pytest.mark.parametrize("changes", [{"version": 99}, {}])
def test_unknown_field_or_no_change_is_refused(hotels, changes):
    (a, r), _ = hotels
    with pytest.raises(ValueError), hotel_tx(a) as c:
        change_room(c, a, r, "user", "user:test", "x", **changes)


def test_app_cannot_change_or_delete_history(hotels):
    (a, r), _ = hotels
    with hotel_tx(a) as c:
        change_room(c, a, r, "user", "user:test", "DND on", dnd=True)
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text("UPDATE room_status_history SET reason = 'changed'"))
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text("DELETE FROM room_status_history"))


def test_hotel_wall(hotels):
    (a, ra), (b, rb) = hotels
    with hotel_tx(b) as c:
        change_room(c, b, rb, "user", "user:test", "DND on", dnd=True)
    with hotel_tx(a) as c:
        assert history(c) == []
        with pytest.raises(NoResultFound):  # hotel B's room is invisible here
            change_room(c, a, rb, "user", "user:test", "x", dnd=True)
    # A history row in hotel A cannot point at hotel B's room.
    with pytest.raises(DBAPIError, match="fk_room_status_history_hotel_id_room_id"), hotel_tx(a) as c:
        c.execute(text("INSERT INTO room_status_history (hotel_id, room_id, from_condition, to_condition, "
                       "from_occupancy, to_occupancy, changed_by_type, changed_by, reason, created_by, updated_by) "
                       "VALUES (:a, :rb, 'dirty', 'dirty', 'vacant', 'vacant', 'user', 'x', 'x', 'x', 'x')"),
                  {"a": a, "rb": rb})  # fmt: skip


def test_event_of_other_hotel_is_refused(hotels):
    (a, ra), (b, _) = hotels
    with hotel_tx(b) as c:
        add_event(c, b, "pms.checkout", "checkout-101", {}, by="test")
        ev_b = c.execute(text("SELECT id FROM events_outbox")).scalar_one()
    with pytest.raises(DBAPIError, match="fk_room_status_history_hotel_id_event_id"), hotel_tx(a) as c:
        change_room(c, a, ra, "pms", "pms:mock", "guest checked out", ev_b, occupancy="vacant")
