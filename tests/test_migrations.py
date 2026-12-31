"""P1-T04: the first tables and the rules the database itself guards. Fake data only."""

import os
import traceback

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from tests.conftest import APP_PASSWORD, owner

TABLES = {"hotels", "roles", "users", "staff", "shifts", "audit_log", "rooms", "events_outbox", "jobs", "agent_runs", "room_status_history",
          "readiness_rule_sets", "tasks", "photos", "ai_calls", "lost_items", "loss_reports", "repairs", "website_requests"}


def add(c, table, **cols):
    cols |= {"created_by": "test", "updated_by": "test"}
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + k for k in cols)}) RETURNING id"
    return c.execute(text(sql), cols).scalar_one()


def hotel(c, name="Test Hotel"):
    return add(c, "hotels", name=name, time_zone="Asia/Kolkata")


def test_tables_exist_and_downgrade_then_upgrade_works(alembic_cfg):
    assert TABLES <= set(inspect(owner()).get_table_names())
    command.downgrade(alembic_cfg, "base")
    assert set(inspect(owner()).get_table_names()) == {"alembic_version"}
    command.upgrade(alembic_cfg, "head")
    assert TABLES <= set(inspect(owner()).get_table_names())


def test_bad_writeback_value_is_rejected():
    with owner().connect() as c, pytest.raises(IntegrityError, match="ck_hotels_pms_writeback_as"):
        add(c, "hotels", name="H", time_zone="Asia/Kolkata", pms_writeback_as="sparkly")


def test_same_role_twice_in_one_hotel_is_rejected():
    with owner().connect() as c:
        h = hotel(c)
        add(c, "roles", hotel_id=h, name="manager")
        with pytest.raises(IntegrityError, match="uq_roles_hotel_id_name"):
            add(c, "roles", hotel_id=h, name="manager")


def test_user_cannot_have_a_role_of_another_hotel():
    with owner().connect() as c:
        a, b = hotel(c, "A"), hotel(c, "B")
        role_a = add(c, "roles", hotel_id=a, name="staff")
        with pytest.raises(IntegrityError, match="fk_users_hotel_id_role_id"):
            add(c, "users", hotel_id=b, role_id=role_a, display_name="Test User")


def test_shift_must_end_after_it_starts():
    with owner().connect() as c:
        h = hotel(c)
        s = add(c, "staff", hotel_id=h, display_name="Test Cleaner", staff_kind="cleaner")
        with pytest.raises(IntegrityError, match="ck_shifts_ends_after_starts"):
            add(c, "shifts", hotel_id=h, staff_id=s, shift_date="2026-12-08",
                starts_at="2026-12-08 09:00+05:30", ends_at="2026-12-08 08:00+05:30")


def test_same_email_twice_is_rejected_ignoring_case():
    with owner().connect() as c:
        a, b = hotel(c, "A"), hotel(c, "B")
        ra, rb = add(c, "roles", hotel_id=a, name="manager"), add(c, "roles", hotel_id=b, name="manager")
        add(c, "users", hotel_id=a, role_id=ra, display_name="One", email="Boss@example.test")
        with pytest.raises(IntegrityError, match="uq_users_email_lower"):
            add(c, "users", hotel_id=b, role_id=rb, display_name="Two", email="boss@example.test")


def test_same_room_number_twice_in_one_hotel_is_rejected():
    with owner().connect() as c:
        a, b = hotel(c, "A"), hotel(c, "B")
        add(c, "rooms", hotel_id=a, number="101", floor=1)
        add(c, "rooms", hotel_id=b, number="101", floor=1)  # another hotel may use the same number
        with pytest.raises(IntegrityError, match="uq_rooms_hotel_id_number"):
            add(c, "rooms", hotel_id=a, number="101", floor=1)


def test_empty_room_number_is_rejected():
    for bad in ("", " ", " 101", "101 "):  # blank, or spaces at the edges
        with owner().connect() as c:
            with pytest.raises(IntegrityError, match="ck_rooms_number"):
                add(c, "rooms", hotel_id=hotel(c), number=bad, floor=1)


def test_room_version_starts_at_1_and_cannot_go_below():
    with owner().connect() as c:
        h = hotel(c)
        r = add(c, "rooms", hotel_id=h, number="101", floor=1)
        assert c.execute(text("SELECT version FROM rooms WHERE id = :r"), {"r": r}).scalar_one() == 1
        with pytest.raises(IntegrityError, match="ck_rooms_version"):
            add(c, "rooms", hotel_id=h, number="102", floor=1, version=0)


def test_app_password_reaches_the_database_only_as_a_hash(alembic_cfg, database, monkeypatch):
    """ISS-021: hk_app's password, even with quote marks in it, is stored only as a SCRAM hash and still works."""
    odd = "fake'pa\\ss$é"  # quote, backslash, dollar, non-English letter
    monkeypatch.setenv("HK_APP_PASSWORD", odd)
    try:
        command.upgrade(alembic_cfg, "head")  # sets the hk_app password again
        with owner().connect() as c:
            stored = c.execute(text("SELECT rolpassword FROM pg_authid WHERE rolname = 'hk_app'")).scalar_one()
        assert stored.startswith("SCRAM-SHA-256$") and odd not in stored
        app = make_url(os.environ["DATABASE_URL"]).set(password=odd)
        with create_engine(app).connect() as c:  # hk_app logs in with the new password
            assert c.execute(text("SELECT current_user")).scalar_one() == "hk_app"
    finally:
        monkeypatch.undo()
        command.upgrade(alembic_cfg, "head")  # put the normal test password back for the other tests
    db_out, db_errs = database.get_logs()
    assert odd not in (db_out + db_errs).decode()


def test_failed_password_change_never_shows_the_password(alembic_cfg, database, monkeypatch, capfd, caplog):
    """ISS-021: a login without rights cannot change hk_app; the error and every log stay clean."""
    with owner().begin() as c:
        c.exec_driver_sql("CREATE ROLE no_rights LOGIN PASSWORD 'fake-no-rights'")
        c.exec_driver_sql("GRANT SELECT ON alembic_version TO no_rights")
    url = make_url(os.environ["MIGRATE_DATABASE_URL"]).set(username="no_rights", password="fake-no-rights")
    monkeypatch.setenv("MIGRATE_DATABASE_URL", url.render_as_string(hide_password=False))
    try:
        with pytest.raises(RuntimeError, match="could not set hk_app password") as err:
            command.upgrade(alembic_cfg, "head")
    finally:
        with owner().begin() as c:
            c.exec_driver_sql("REVOKE ALL ON alembic_version FROM no_rights")
            c.exec_driver_sql("DROP ROLE no_rights")
    out, errs = capfd.readouterr()
    db_out, db_errs = database.get_logs()
    shown = "".join(traceback.format_exception(err.value)) + out + errs + caplog.text + (db_out + db_errs).decode()
    assert "permission denied" in (db_out + db_errs).decode()  # the database really refused and logged it
    assert APP_PASSWORD not in shown


def test_0027_marks_only_the_report_of_the_guest_in_the_room(alembic_cfg):
    """Open guest reports from before 0027: the guest in the room keeps theirs, an earlier guest's and the staff's stay out."""
    with owner().begin() as c:
        h = hotel(c)
        rooms = [add(c, "rooms", hotel_id=h, number=str(n), floor=1, occupancy=o) for n, o in ((1, "occupied"), (2, "vacant"), (3, "occupied"), (4, "occupied"))]
        for r in rooms:
            by = "test" if r == rooms[3] else "guest"
            c.execute(text("INSERT INTO repairs (hotel_id, room_id, item, blocks_room, created_at, created_by, updated_by) "
                           "VALUES (:h, :r, 'other', false, now() - interval '1 hour', :by, 'test')"), {"h": h, "r": r, "by": by})  # fmt: skip
        c.execute(text("INSERT INTO events_outbox (hotel_id, event_name, idempotency_key, payload, created_by, updated_by) "
                       "VALUES (:h, 'pms.checkout', 'old', jsonb_build_object('room_id', CAST(:r AS text)), 'test', 'test')"), {"h": h, "r": str(rooms[2])})
        # room 3 also has the report of the guest who is there now: going back must work with two open ones, and keeps the newest
        c.execute(text("INSERT INTO repairs (hotel_id, room_id, item, blocks_room, guest_now, created_at, created_by, updated_by) "
                       "VALUES (:h, :r, 'other', false, true, now() + interval '1 second', 'guest', 'new')"), {"h": h, "r": rooms[2]})
    try:
        command.downgrade(alembic_cfg, "0026")
        command.upgrade(alembic_cfg, "head")
        with owner().connect() as c:
            assert c.execute(text("SELECT room_id FROM repairs WHERE hotel_id = :h AND guest_now ORDER BY room_id"), {"h": h}).scalars().all() == [rooms[0], rooms[2]]
            assert c.execute(text("SELECT updated_by FROM repairs WHERE room_id = :r AND fixed_at IS NULL"), {"r": rooms[2]}).scalars().all() == ["new"]
    finally:
        command.upgrade(alembic_cfg, "head")


def test_0032_goes_back_with_sign_ups_and_two_guest_reports(alembic_cfg):
    with owner().begin() as c:
        h = hotel(c)
        add(c, "roles", hotel_id=h, name="front_desk")
        u = add(c, "users", hotel_id=h, display_name="New", email="back@example.test", is_active=False)
        r = add(c, "rooms", hotel_id=h, number="101", floor=1)
        for words in ("AC not working", "The lamp"):
            add(c, "repairs", hotel_id=h, room_id=r, item="other", blocks_room=False, details=words, guest_now=True)
    with owner().connect() as c, pytest.raises(IntegrityError, match="ck_users_role_when_on"):
        c.execute(text("UPDATE users SET is_active = true WHERE id = :u"), {"u": u})
    command.downgrade(alembic_cfg, "0031")
    with owner().connect() as c:
        assert c.execute(text("SELECT r.name FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id = :u"), {"u": u}).scalar() == "front_desk"
        assert c.execute(text("SELECT details, guest_now FROM repairs WHERE room_id = :r ORDER BY id"), {"r": r}).all() == [("AC not working", False), ("The lamp", True)]
    command.upgrade(alembic_cfg, "head")
