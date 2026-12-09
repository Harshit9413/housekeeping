"""P1-T04: the first tables and the rules the database itself guards. Fake data only."""

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from tests.conftest import owner

TABLES = {"hotels", "roles", "users", "staff", "shifts", "audit_log", "rooms"}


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
