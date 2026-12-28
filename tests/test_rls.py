"""P1-T06: hotel walls in the database (row-level security through the non-owner app login hk_app).

Fake data only. owner() adds data; engine() / hotel_tx() are the app's own login (hk_app).
"""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from db import engine, hotel_tx, set_hotel
from tests.conftest import owner

TABLES = ("hotels", "roles", "users", "staff", "shifts", "audit_log", "rooms", "events_outbox", "jobs", "agent_runs", "room_status_history",
          "readiness_rule_sets", "tasks", "photos", "ai_calls", "lost_items", "loss_reports", "guest_requests", "minibar_uses",
          "repairs", "website_requests")


def add(c, table, **cols):
    cols |= {"created_by": "test", "updated_by": "test"}
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + k for k in cols)}) RETURNING id"
    return c.execute(text(sql), cols).scalar_one()


@pytest.fixture
def two_hotels():
    """Hotels A and B, each with one row in every table. Returns (a, b)."""
    ids = []
    with owner().begin() as c:
        for name in ("Fake Hotel A", "Fake Hotel B"):
            h = add(c, "hotels", name=name, time_zone="Asia/Kolkata")
            r = add(c, "roles", hotel_id=h, name="staff")
            u = add(c, "users", hotel_id=h, role_id=r, display_name=f"Cleaner {name[-1]}1")
            s = add(c, "staff", hotel_id=h, user_id=u, display_name=f"Cleaner {name[-1]}1", staff_kind="cleaner")
            add(c, "shifts", hotel_id=h, staff_id=s, shift_date="2026-12-08",
                starts_at="2026-12-08 08:00+05:30", ends_at="2026-12-08 16:00+05:30")  # fmt: skip
            add(c, "audit_log", hotel_id=h, actor_type="system", actor_id="test", action="test")
            rm = add(c, "rooms", hotel_id=h, number="101", floor=1)
            e = add(c, "events_outbox", hotel_id=h, event_name="pms.checkout", idempotency_key="k1")
            add(c, "jobs", hotel_id=h, kind="room.check_ready")
            add(c, "agent_runs", hotel_id=h, agent_name="agent:#4", input_event_id=e, status="ok", started_at="2026-12-10 08:00+00")
            add(c, "room_status_history", hotel_id=h, room_id=rm, from_condition="dirty", to_condition="dirty",
                from_occupancy="vacant", to_occupancy="vacant", changed_by_type="user", changed_by="test", reason="test")  # fmt: skip
            add(c, "readiness_rule_sets", hotel_id=h, version=1,
                rules='{"R1": true, "R2": true, "R3": true, "R4": true, "R5": true, "R6": true}')  # fmt: skip
            t = add(c, "tasks", hotel_id=h, room_id=rm, staff_id=s)
            add(c, "photos", hotel_id=h, task_id=t, slot="bed", sha256="0" * 64)
            add(c, "ai_calls", hotel_id=h, agent="agent:#3", model="claude-opus-5-5", mode="fake", status="ok", ms=0)
            li = add(c, "lost_items", hotel_id=h, room_id=rm, description="Black phone", category="electronics",
                     hold_until="2027-01-15 00:00+00")  # fmt: skip
            add(c, "loss_reports", hotel_id=h, description="Black phone", category="electronics", status="matched", lost_item_id=li)
            add(c, "guest_requests", hotel_id=h, room_id=rm, item="towels", qty=2, staff_id=s)
            add(c, "minibar_uses", hotel_id=h, room_id=rm, task_id=t, item="water", qty=1, cleaning_type="stayover")
            add(c, "repairs", hotel_id=h, room_id=rm, item="leak", blocks_room=True)
            add(c, "website_requests", hotel_id=h, kind="message", name="Fake Guest", email="guest@example.test", message="Hi")
            ids.append(h)
    return ids


def count(c, table, hotel_id):
    col = "id" if table == "hotels" else "hotel_id"
    return c.execute(text(f"SELECT count(*) FROM {table} WHERE {col} = :h"), {"h": hotel_id}).scalar_one()


def test_app_login_is_not_owner_superuser_or_bypassrls():
    with engine().connect() as c:
        me = c.execute(text("SELECT rolname, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"))
        assert tuple(me.one()) == ("hk_app", False, False)
        owned = "SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND tableowner = current_user"
        assert c.execute(text(owned)).scalar_one() == 0


def test_every_hotel_table_has_a_forced_wall():
    """A new table with hotel_id but no wall fails here."""
    with owner().connect() as c:
        tables = c.execute(text("""
            SELECT c.relname, c.relrowsecurity AND c.relforcerowsecurity AS forced,
                   EXISTS (SELECT FROM pg_policies p WHERE p.tablename = c.relname AND p.policyname = 'hotel_wall')
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'r'
              AND (c.relname = 'hotels' OR EXISTS (SELECT FROM information_schema.columns i
                   WHERE i.table_schema = 'public' AND i.table_name = c.relname AND i.column_name = 'hotel_id'))
        """)).all()  # fmt: skip
    assert {t[0] for t in tables} >= set(TABLES)
    assert [t for t in tables if not (t[1] and t[2])] == []


def test_rls_raw_sql_hides_other_hotel(two_hotels):
    a, b = two_hotels
    with hotel_tx(a) as c:
        for table in TABLES:
            assert (count(c, table, a), count(c, table, b)) == (1, 0), table
            assert c.execute(text(f"SELECT count(DISTINCT {'id' if table == 'hotels' else 'hotel_id'}) FROM {table}")).scalar_one() == 1


def test_rls_no_hotel_set_returns_nothing(two_hotels):
    a, _ = two_hotels
    with engine().connect() as c:
        for table in TABLES:
            assert c.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0, table
        # After a transaction with a hotel ends, the setting is empty again: still nothing, no error.
        set_hotel(c, a)
        c.commit()
        assert c.execute(text("SELECT count(*) FROM users")).scalar_one() == 0


def test_rls_cannot_write_into_or_change_other_hotel(two_hotels):
    a, b = two_hotels
    with hotel_tx(a) as c:
        assert c.execute(text("UPDATE users SET display_name = 'X' WHERE hotel_id = :b"), {"b": b}).rowcount == 0
        assert c.execute(text("DELETE FROM shifts WHERE hotel_id = :b"), {"b": b}).rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        add(c, "roles", hotel_id=b, name="manager")
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        c.execute(text("UPDATE staff SET hotel_id = :b"), {"b": b})
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        add(c, "rooms", hotel_id=b, number="999", floor=9)
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        c.execute(text("UPDATE rooms SET hotel_id = :b"), {"b": b})
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:  # P2-T10: no task in B's rooms
        add(c, "tasks", hotel_id=b, room_id=c.execute(text("SELECT id FROM rooms")).scalar_one())
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:  # P2-T09: A cannot switch off B's rules
        add(c, "readiness_rule_sets", hotel_id=b, version=2,
            rules='{"R1": true, "R2": false, "R3": false, "R4": true, "R5": true, "R6": true}')  # fmt: skip


def test_audit_log_is_append_only_for_the_app(two_hotels):
    a, _ = two_hotels
    with hotel_tx(a) as c:
        add(c, "audit_log", hotel_id=a, actor_type="system", actor_id="test", action="test")
    for sql in ("UPDATE audit_log SET reason = 'x'", "DELETE FROM audit_log"):
        with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
            c.execute(text(sql))


def test_app_cannot_delete_a_room(two_hotels):
    """Rooms are kept for history, never deleted (retire flag comes in P2-T08)."""
    a, _ = two_hotels
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text("DELETE FROM rooms"))


def test_app_cannot_make_a_hotel():
    with pytest.raises(DBAPIError, match="permission denied"), engine().begin() as c:
        add(c, "hotels", name="Sneaky Hotel", time_zone="Asia/Kolkata")


def test_lost_and_found_stays_inside_the_hotel(two_hotels):
    """Lost & Found (0016): A cannot see, add into, change, re-link or delete B's items and reports."""
    a, b = two_hotels
    with owner().connect() as c:
        b_item = c.execute(text("SELECT id FROM lost_items WHERE hotel_id = :b"), {"b": b}).scalar_one()
    with hotel_tx(a) as c:
        assert c.execute(text("UPDATE lost_items SET status = 'held' WHERE hotel_id = :b"), {"b": b}).rowcount == 0
        assert c.execute(text("UPDATE loss_reports SET status = 'closed' WHERE hotel_id = :b"), {"b": b}).rowcount == 0
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        add(c, "lost_items", hotel_id=b, place="lobby", description="Ring", category="jewellery", hold_until="2027-03-15 00:00+00")
    with pytest.raises(DBAPIError, match="row-level security"), hotel_tx(a) as c:
        add(c, "loss_reports", hotel_id=b, description="Ring", category="jewellery")
    with pytest.raises(DBAPIError, match="fk_loss_reports_hotel_id_lost_item_id"), hotel_tx(a) as c:
        c.execute(text("UPDATE loss_reports SET status = 'matched', lost_item_id = :i"), {"i": b_item})
    with pytest.raises(DBAPIError, match="fk_photos_hotel_id_lost_item_id"), hotel_tx(a) as c:
        add(c, "photos", hotel_id=a, lost_item_id=b_item, slot="item", sha256="0" * 64)


def test_a_photo_cannot_point_at_another_hotels_repair(two_hotels):
    a, b = two_hotels
    with owner().connect() as c:
        b_repair = c.execute(text("SELECT id FROM repairs WHERE hotel_id = :b"), {"b": b}).scalar_one()
    with pytest.raises(DBAPIError, match="fk_photos_hotel_id_repair_id"), hotel_tx(a) as c:
        add(c, "photos", hotel_id=a, repair_id=b_repair, slot="repair", sha256="0" * 64)


@pytest.mark.parametrize("sql", ["DELETE FROM lost_items", "DELETE FROM loss_reports",
                                 "UPDATE lost_items SET description = 'x'", "UPDATE lost_items SET hold_until = now()",
                                 "UPDATE lost_items SET valuable = true", "UPDATE loss_reports SET description = 'x'",
                                 "DELETE FROM guest_requests", "UPDATE guest_requests SET item = 'pillows'",
                                 "UPDATE guest_requests SET room_id = room_id", "UPDATE guest_requests SET qty = 1",
                                 "DELETE FROM minibar_uses", "UPDATE minibar_uses SET qty = 1", "UPDATE minibar_uses SET item = 'beer'",
                                 "DELETE FROM repairs", "UPDATE repairs SET item = 'other'", "UPDATE repairs SET created_by = 'x'",
                                 "DELETE FROM website_requests", "UPDATE website_requests SET name = 'x'"])
def test_app_cannot_delete_lost_and_found_or_change_what_was_found(two_hotels, sql):
    """Rows are kept for the record; what was found and its hold date are fixed once written."""
    a, _ = two_hotels
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text(sql))
