"""P1-T07: make seed adds 1 fake hotel (Hotel B removed, D-032), runs only once, and its printed logins work. Fake data only."""

import contextlib
import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from api import auth, main
from db import seed
from tests.conftest import owner


def run_seed() -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        seed.main()
    return out.getvalue()


@pytest.fixture(scope="module")
def logins():
    """Runs the seed once. Returns {person: (hotel, login, secret)} from what it printed."""
    rows = [line.strip().split(" | ") for line in run_seed().splitlines() if line.startswith("  ")]
    return {person.strip(): (hotel, login, secret) for hotel, person, login, secret in rows}


def hotel_id(name):
    with owner().connect() as c:
        return c.execute(text("SELECT id FROM hotels WHERE name = :n"), {"n": name}).scalar_one()


def counts(name):
    with owner().connect() as c:
        h = hotel_id(name)
        q = lambda sql: [tuple(r) for r in c.execute(text(sql), {"h": h})]  # noqa: E731
        return {
            "floors": q("SELECT floor, count(*) FROM rooms WHERE hotel_id = :h GROUP BY floor ORDER BY floor"),
            "staff": dict(q("SELECT staff_kind, count(*) FROM staff WHERE hotel_id = :h GROUP BY staff_kind")),
            "users": dict(q("""SELECT r.name, count(*) FROM users u JOIN roles r ON r.id = u.role_id
                               WHERE u.hotel_id = :h GROUP BY r.name""")),
            "rule_sets": q("SELECT version FROM readiness_rule_sets WHERE hotel_id = :h"),  # P2-T09
        }


def test_hotel_a_has_50_rooms_on_3_floors_and_its_people(logins):
    a = counts("Demo Hotel A")
    assert a["floors"] == [(1, 17), (2, 17), (3, 16)]
    assert a["staff"] == {"cleaner": 8, "maintenance": 2, "supervisor": 1, "front_desk": 1, "manager": 1}
    assert a["users"] == {"staff": 8, "maintenance": 2, "supervisor": 1, "front_desk": 1, "manager": 1, "admin": 1}


def test_rooms_are_numbered_by_floor(logins):
    with owner().connect() as c:
        numbers = c.execute(text("SELECT number FROM rooms WHERE hotel_id = :h ORDER BY number"),
                            {"h": hotel_id("Demo Hotel A")}).scalars().all()  # fmt: skip
    assert (numbers[0], numbers[16], numbers[17], numbers[34], numbers[-1]) == ("101", "117", "201", "301", "316")


def test_hotel_gets_rule_set_version_1_with_all_six_rules_on(logins):
    """P2-T09, owner's answer 3: seed default is R1–R6 all on.
    P2-T13 (D-025 item 6): version 2 adds R2 (photos) off for the demo; version 1 stays as it was (add-only)."""
    all_on = {f"R{i}": True for i in range(1, 7)}
    with owner().connect() as c:
        rows = c.execute(text("SELECT version, rules FROM readiness_rule_sets WHERE hotel_id = :h ORDER BY version"),
                         {"h": hotel_id("Demo Hotel A")}).all()  # fmt: skip
    assert [tuple(r) for r in rows] == [(1, all_on), (2, all_on | {"R2": False})]


def test_second_run_changes_nothing(logins):
    before = counts("Demo Hotel A")
    out = run_seed()
    assert "Already seeded" in out
    # D-018: the phone setup link is printed again, with the hotel id and nothing secret.
    assert f"Demo Hotel A: http://localhost:5173/?hotel={hotel_id('Demo Hotel A')}" in out
    assert "Demo Hotel B" not in out  # D-032
    assert counts("Demo Hotel A") == before


def test_no_secret_is_stored_in_plain_text(logins):
    with owner().connect() as c:
        sql = """SELECT coalesce(password_hash, '') || coalesce(pin_hash, '') FROM users u JOIN hotels h ON h.id = u.hotel_id
                 WHERE h.name LIKE 'Demo Hotel _'"""
        stored = c.execute(text(sql)).scalars().all()
    assert len(stored) == 14
    assert all(s.startswith("$argon2id$") for s in stored)
    assert not any(secret in s for _, _, secret in logins.values() for s in stored)


def test_every_printed_login_works_with_the_right_role_and_hotel(logins):
    role = {"Manager": "manager", "Supervisor": "supervisor", "Front Desk": "front_desk", "Admin": "admin",
            "Cleaner": "staff", "Maintenance": "maintenance"}  # fmt: skip
    assert len(logins) == 14
    assert {hotel for hotel, _, _ in logins.values()} == {"Demo Hotel A"}  # D-032: no Hotel B
    for person, (hotel, login, secret) in logins.items():
        cl = TestClient(main.app, base_url="https://testserver")
        if login.startswith("PIN, user id "):
            body = {"user_id": login.removeprefix("PIN, user id "), "pin": secret, "device": "phone-1"}
            r = cl.post("/api/v1/auth/pin-login", json=body)
        else:
            assert login.endswith("@example.test"), person  # fake emails only
            r = cl.post("/api/v1/auth/login", json={"email": login, "password": secret})
        assert r.status_code == 200, person
        me = cl.get("/api/v1/auth/me").json()
        assert (me["role"], me["hotel_name"]) == (role[person.rsplit(" ", 1)[0]], hotel), person


def test_seed_hashes_like_the_login_code():
    s, a = seed.ph, auth.ph
    assert (s.time_cost, s.memory_cost, s.parallelism) == (a.time_cost, a.memory_cost, a.parallelism)


def test_demo_is_ready_for_the_cleaning_loop(logins):
    """P3: rooms start occupied and clean (so "Guest checked out" works), flags show, every cleaner can get work today."""
    with owner().connect() as c:
        a = hotel_id("Demo Hotel A")
        rooms = c.execute(text("SELECT occupancy, condition, count(*) FROM rooms WHERE hotel_id = :h GROUP BY 1, 2"), {"h": a}).all()
        assert [tuple(r) for r in rooms] == [("occupied", "clean", 50)]
        flags = c.execute(text("SELECT vip, early_arrival, late_checkout FROM rooms WHERE hotel_id = :h AND number IN ('101', '102', '103') "
                               "ORDER BY number"), {"h": a}).all()  # fmt: skip
        assert [tuple(f) for f in flags] == [(True, False, False), (False, True, False), (False, False, True)]
        ready = c.execute(text("SELECT count(*) FROM staff s JOIN shifts sh ON sh.staff_id = s.id JOIN hotels h ON h.id = s.hotel_id "
                               "WHERE s.hotel_id = :h AND s.staff_kind = 'cleaner' AND s.max_credits_per_shift = 8 "
                               "AND sh.shift_date = (now() AT TIME ZONE h.time_zone)::date AND now() BETWEEN sh.starts_at AND sh.ends_at"),
                          {"h": a}).scalar_one()  # fmt: skip
        assert ready == 8
