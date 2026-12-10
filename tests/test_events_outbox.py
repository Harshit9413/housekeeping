"""P2-T04: events table (outbox). Five features only: table, same step, no duplicates, hotel wall, status.
P2-T06: a new event adds one `event.route` job in the same step; the same event twice adds no second job.

Fake data only. owner() adds hotels; app code runs as hk_app inside hotel_tx(), so the hotel wall is in force.
"""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from db import hotel_tx
from db.events import add_event
from db.jobs import run_one
from tests.conftest import owner


@pytest.fixture
def hotels():
    """Two fresh fake hotels: (a, b)."""
    with owner().begin() as c:
        return [
            c.execute(text("INSERT INTO hotels (name, time_zone, created_by, updated_by) "
                           "VALUES (:n, 'Asia/Kolkata', 'test', 'test') RETURNING id"), {"n": n}).scalar_one()
            for n in ("Fake Events Hotel A", "Fake Events Hotel B")
        ]  # fmt: skip


def events(c):
    return c.execute(text("SELECT event_name, idempotency_key, status FROM events_outbox")).all()


def checkout(c, hotel_id, key="checkout-101"):
    return add_event(c, hotel_id, "pms.checkout", key, {"room_id": str(uuid.uuid4())}, by="test")


def test_event_is_saved_as_pending(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        assert checkout(c, a) is True
    with hotel_tx(a) as c:
        assert events(c) == [("pms.checkout", "checkout-101", "pending")]


def test_event_and_change_are_saved_together_or_not_at_all(hotels):
    """Outbox: if the change fails, its event is not saved either."""
    a, _ = hotels
    with pytest.raises(RuntimeError), hotel_tx(a) as c:
        c.execute(text("INSERT INTO rooms (hotel_id, number, floor, created_by, updated_by) "
                       "VALUES (:h, '101', 1, 'test', 'test')"), {"h": a})  # fmt: skip
        checkout(c, a)
        raise RuntimeError("the change failed after the event was added")
    with hotel_tx(a) as c:
        assert events(c) == []
        assert c.execute(text("SELECT count(*) FROM rooms")).scalar_one() == 0
        assert c.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 0  # P2-T06: no job either


def test_same_event_twice_is_saved_once_and_does_not_undo_the_change(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        assert checkout(c, a) is True
    with hotel_tx(a) as c:
        c.execute(text("INSERT INTO rooms (hotel_id, number, floor, created_by, updated_by) "
                       "VALUES (:h, '102', 1, 'test', 'test')"), {"h": a})  # fmt: skip
        assert checkout(c, a) is False  # repeat: skipped, no error
    with hotel_tx(a) as c:
        assert len(events(c)) == 1
        assert c.execute(text("SELECT count(*) FROM rooms")).scalar_one() == 1  # the change was kept


def test_same_key_in_two_hotels_is_two_events(hotels):
    a, b = hotels
    for h in (a, b):
        with hotel_tx(h) as c:
            assert checkout(c, h) is True


def test_hotel_sees_only_its_own_events(hotels):
    a, b = hotels
    with hotel_tx(a) as c:
        checkout(c, a, "a-only")
    with hotel_tx(b) as c:
        assert events(c) == []
        assert c.execute(text("UPDATE events_outbox SET status = 'sent'")).rowcount == 0


def test_hotel_cannot_add_an_event_for_another_hotel(hotels):
    a, b = hotels
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        checkout(c, b)


def test_status_can_be_sent_or_failed_and_nothing_else(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        checkout(c, a, "k1")
        checkout(c, a, "k2")
        c.execute(text("UPDATE events_outbox SET status = 'sent', updated_by = 'system' WHERE idempotency_key = 'k1'"))
        c.execute(text("UPDATE events_outbox SET status = 'failed', updated_by = 'system' WHERE idempotency_key = 'k2'"))
    with hotel_tx(a) as c:
        assert sorted(r[2] for r in events(c)) == ["failed", "sent"]
    with pytest.raises(DBAPIError, match="ck_events_outbox_status"), hotel_tx(a) as c:
        c.execute(text("UPDATE events_outbox SET status = 'lost'"))


@pytest.mark.parametrize("sql", [
    "DELETE FROM events_outbox",
    "UPDATE events_outbox SET payload = '{}'",
    "UPDATE events_outbox SET event_name = 'room_ready'",
    "UPDATE events_outbox SET idempotency_key = 'other'",
])  # fmt: skip
def test_app_cannot_delete_or_rewrite_an_event(hotels, sql):
    """Events are kept as written; only the status (and who changed it) may change."""
    a, _ = hotels
    with hotel_tx(a) as c:
        checkout(c, a)
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text(sql))


def test_empty_event_name_or_key_is_refused(hotels):
    a, _ = hotels
    for name, key in (("", "k"), ("room_ready", "")):
        with pytest.raises(DBAPIError, match="ck_events_outbox_not_empty"), hotel_tx(a) as c:
            add_event(c, a, name, key, {}, by="test")


def jobs(c):
    return c.execute(text("SELECT kind, payload->>'event_id' FROM jobs")).all()


def test_webhook_same_event_once(hotels):
    """P2-T06 (name kept from TEST_PLAN; no webhook yet): same event twice → 1 event, 1 job, handler runs once."""
    a, _ = hotels
    while run_one({}):  # empty queue: run_one takes the oldest pending job of any hotel
        pass
    with hotel_tx(a) as c:
        assert checkout(c, a) is True
    with hotel_tx(a) as c:
        assert checkout(c, a) is False
    with hotel_tx(a) as c:
        event_id = str(c.execute(text("SELECT id FROM events_outbox")).scalar_one())
        assert jobs(c) == [("event.route", event_id)]
    seen = []
    while run_one({"event.route": lambda c, h, p: seen.append(p["event_id"])}):
        pass
    assert seen == [event_id]
