"""P1-T05: login (password, PIN with lock), PIN reset, role check. Fake data only."""

import uuid

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from api import auth, main
from tests.conftest import owner

PASSWORD = "fake-pass-123"
PIN = "4821"
WEB_ROLES = ("manager", "supervisor", "front_desk", "admin")


def add(c, table, **cols):
    cols |= {"created_by": "test", "updated_by": "test"}
    sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(':' + k for k in cols)}) RETURNING id"
    return c.execute(text(sql), cols).scalar_one()


@pytest.fixture
def hotel():
    """A fresh fake hotel with one user per role. Returns {"id", role: user_id}."""
    with owner().begin() as c:
        h = add(c, "hotels", name="Fake Hotel", time_zone="Asia/Kolkata")
        out = {"id": h}
        for role in ("manager", "supervisor", "front_desk", "staff", "maintenance", "admin"):
            r = add(c, "roles", hotel_id=h, name=role)
            web = role in WEB_ROLES
            out[role] = add(
                c, "users", hotel_id=h, role_id=r, display_name=f"Fake {role}",
                email=f"{role}-{uuid.uuid4().hex[:8]}@example.test" if web else None,
                password_hash=auth.ph.hash(PASSWORD) if web else None,
                pin_hash=None if web else auth.ph.hash(PIN),
            )  # fmt: skip
    return out


def client():
    # https base URL: the cookie is Secure, so it is only sent back over https.
    return TestClient(main.app, base_url="https://testserver")


def email(user_id):
    with owner().connect() as c:
        return c.execute(text("SELECT email FROM users WHERE id = :i"), {"i": user_id}).scalar_one()


def login(user_id):
    cl = client()
    assert cl.post("/api/v1/auth/login", json={"email": email(user_id), "password": PASSWORD}).status_code == 200
    return cl


def pin_login(cl, user_id, pin=PIN, device="phone-1"):
    return cl.post("/api/v1/auth/pin-login", json={"user_id": str(user_id), "pin": pin, "device": device})


def audit(user_id):
    with owner().connect() as c:
        sql = "SELECT action, actor_id, after::text FROM audit_log WHERE row_id = :i ORDER BY at, id"
        rows = c.execute(text(sql), {"i": user_id})
        return [tuple(r) for r in rows]


def test_password_login_sets_safe_cookie_and_me_works(hotel):
    cl = client()
    r = cl.post("/api/v1/auth/login", json={"email": email(hotel["manager"]).upper(), "password": PASSWORD})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    for flag in ("hk_session=", "HttpOnly", "Secure", "SameSite=strict", "Max-Age=43200"):
        assert flag in cookie
    me = cl.get("/api/v1/auth/me").json()
    assert me == {
        "user_id": str(hotel["manager"]), "display_name": "Fake manager", "role": "manager",
        "hotel_id": str(hotel["id"]), "hotel_name": "Fake Hotel", "language": "en",
    }  # fmt: skip


def test_wrong_password_and_unknown_email_get_the_same_401(hotel):
    cl = client()
    a = cl.post("/api/v1/auth/login", json={"email": email(hotel["manager"]), "password": "wrong-pass"})
    b = cl.post("/api/v1/auth/login", json={"email": "nobody@example.test", "password": "wrong-pass"})
    assert a.status_code == b.status_code == 401
    assert a.json()["code"] == b.json()["code"] == "INVALID_LOGIN"
    assert "set-cookie" not in a.headers


def test_phone_roles_cannot_use_password_login(hotel):
    with owner().begin() as c:
        c.execute(
            text("UPDATE users SET email = :e, password_hash = :p WHERE id = :i"),
            {"e": f"st-{uuid.uuid4().hex[:8]}@example.test", "p": auth.ph.hash(PASSWORD), "i": hotel["staff"]},
        )
    r = client().post("/api/v1/auth/login", json={"email": email(hotel["staff"]), "password": PASSWORD})
    assert r.status_code == 401


def test_me_without_cookie_or_with_forged_cookie_is_401(hotel):
    assert client().get("/api/v1/auth/me").status_code == 401
    cl = client()
    cl.cookies.set("hk_session", f"{hotel['admin']}.9999999999.forged", domain="testserver")
    r = cl.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.json()["code"] == "NOT_LOGGED_IN"


def test_error_body_has_the_one_error_shape(hotel):
    r = client().get("/api/v1/auth/me")
    assert set(r.json()) == {"code", "message", "details", "request_id"}
    assert r.json()["request_id"] == r.headers["X-Request-ID"]


def test_bad_input_is_400_and_never_echoes_the_pin(hotel):
    r = pin_login(client(), hotel["staff"], pin="12ab-secret")
    assert r.status_code == 400
    assert r.json()["code"] == "BAD_INPUT"
    assert "12ab-secret" not in r.text


def test_pin_users_lists_only_phone_users_of_that_hotel(hotel):
    with owner().begin() as c:
        other = add(c, "hotels", name="Other Fake Hotel", time_zone="Asia/Kolkata")
        r = add(c, "roles", hotel_id=other, name="staff")
        add(c, "users", hotel_id=other, role_id=r, display_name="Other cleaner", pin_hash=auth.ph.hash(PIN))
    r = client().get("/api/v1/auth/pin-users", params={"hotel": str(hotel["id"]), "device": "phone-1"})
    assert r.status_code == 200
    assert sorted(u["display_name"] for u in r.json()) == ["Fake maintenance", "Fake staff"]
    assert set(r.json()[0]) == {"user_id", "display_name"}


def test_pin_login_works_for_staff(hotel):
    cl = client()
    r = pin_login(cl, hotel["staff"])
    assert r.status_code == 200
    assert cl.get("/api/v1/auth/me").json()["role"] == "staff"


def test_pin_login_refuses_web_roles(hotel):
    with owner().begin() as c:
        c.execute(text("UPDATE users SET pin_hash = :p WHERE id = :i"), {"p": auth.ph.hash(PIN), "i": hotel["manager"]})
    assert pin_login(client(), hotel["manager"]).status_code == 401


def test_five_wrong_pins_lock_the_person_and_audit_never_holds_the_pin(hotel):
    cl = client()
    for _ in range(4):
        assert pin_login(cl, hotel["staff"], pin="0000").status_code == 401
    r = pin_login(cl, hotel["staff"], pin="0000")
    assert r.status_code == 423
    assert r.json()["code"] == "PIN_LOCKED"
    assert r.json()["message"] == "Locked for 5 minutes. Ask your supervisor."
    # Locked: even the right PIN, from another phone, is refused.
    assert pin_login(cl, hotel["staff"], device="phone-2").status_code == 423
    rows = audit(hotel["staff"])
    assert [a for a, _, _ in rows] == ["pin_failed"] * 5 + ["pin_locked"]
    assert all('"device": "phone-1"' in after for _, _, after in rows)
    assert not any(PIN in after or "0000" in after for _, _, after in rows)


def test_five_wrong_pins_on_one_phone_lock_that_phone(hotel):
    cl, device = client(), f"phone-{uuid.uuid4().hex[:8]}"
    for user in ("staff", "staff", "staff", "maintenance", "maintenance"):
        assert pin_login(cl, hotel[user], pin="0000", device=device).status_code == 401
    # Neither person is locked, but the phone is.
    assert pin_login(cl, hotel["staff"], device=device).status_code == 423
    assert pin_login(cl, hotel["staff"], device="another-phone").status_code == 200


def test_right_pin_resets_the_wrong_count(hotel):
    cl = client()
    for _ in range(4):
        pin_login(cl, hotel["staff"], pin="0000", device="phone-a")
    assert pin_login(cl, hotel["staff"], device="phone-b").status_code == 200
    assert pin_login(cl, hotel["staff"], pin="0000", device="phone-c").status_code == 401  # not locked


@pytest.mark.parametrize("role", ["manager", "supervisor", "admin"])
def test_pin_reset_by_allowed_roles_unlocks_and_is_audited(hotel, role):
    cl = client()
    for _ in range(5):
        pin_login(cl, hotel["staff"], pin="0000", device=f"phone-{role}")
    boss = login(hotel[role])
    r = boss.post("/api/v1/auth/pin-reset", json={"user_id": str(hotel["staff"]), "new_pin": "7395"})
    assert r.status_code == 204
    assert pin_login(client(), hotel["staff"], pin="7395", device="fresh-phone").status_code == 200
    action, actor, after = audit(hotel["staff"])[-1]
    assert (action, actor) == ("pin_reset", str(hotel[role]))
    assert "7395" not in after


def test_pin_reset_refused_for_front_desk_and_staff(hotel):
    body = {"user_id": str(hotel["maintenance"]), "new_pin": "7395"}
    r = login(hotel["front_desk"]).post("/api/v1/auth/pin-reset", json=body)
    assert r.status_code == 403
    assert r.json()["code"] == "FORBIDDEN"
    cl = client()
    pin_login(cl, hotel["staff"])
    assert cl.post("/api/v1/auth/pin-reset", json=body).status_code == 403


def test_pin_reset_for_another_hotels_user_is_404(hotel):
    with owner().begin() as c:
        other = add(c, "hotels", name="Other Fake Hotel", time_zone="Asia/Kolkata")
        r = add(c, "roles", hotel_id=other, name="staff")
        target = add(c, "users", hotel_id=other, role_id=r, display_name="Other cleaner", pin_hash=auth.ph.hash(PIN))
    r = login(hotel["manager"]).post("/api/v1/auth/pin-reset", json={"user_id": str(target), "new_pin": "7395"})
    assert r.status_code == 404
    assert pin_login(client(), target).status_code == 200  # the other hotel's PIN still works


def test_logout_ends_the_session(hotel):
    cl = login(hotel["supervisor"])
    assert cl.post("/api/v1/auth/logout").status_code == 204
    assert cl.get("/api/v1/auth/me").status_code == 401


def test_inactive_user_session_stops_working(hotel):
    cl = login(hotel["manager"])
    with owner().begin() as c:
        c.execute(text("UPDATE users SET is_active = false WHERE id = :i"), {"i": hotel["manager"]})
    assert cl.get("/api/v1/auth/me").status_code == 401


PUBLIC = {"/api/v1/health", "/api/v1/auth/login", "/api/v1/auth/pin-users", "/api/v1/auth/pin-login"}


def test_every_route_has_permission_check():
    """API_SPEC §2.3: one shared check on every route. A new route without it fails here."""

    def checked(dep):
        return getattr(dep.call, "roles", None) is not None or any(checked(d) for d in dep.dependencies)

    routes = [r for r in main.app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/v1")]
    missing = [r.path for r in routes if r.path not in PUBLIC and not checked(r.dependant)]
    assert routes and missing == []
