"""P1-T05: login (password, PIN with lock), PIN reset, role check. Fake data only."""

import hashlib
import uuid

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from api import auth, main
from tests.conftest import owner

PASSWORD = "fake-pass-123"
PIN = "482193"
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


def dev(name):
    """A phone id in the one allowed shape (32 hex characters), made from a readable test name."""
    return hashlib.md5(name.encode()).hexdigest()


def pin_login(cl, user_id, pin=PIN, device="phone-1"):
    return cl.post("/api/v1/auth/pin-login", json={"user_id": str(user_id), "pin": pin, "device": dev(device)})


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
    for flag in ("hk_session=", "HttpOnly", "Secure", "SameSite=strict", "Max-Age=86400"):
        assert flag in cookie
    me = cl.get("/api/v1/auth/me").json()
    assert me == {
        "user_id": str(hotel["manager"]), "display_name": "Fake manager", "role": "manager",
        "hotel_id": str(hotel["id"]), "hotel_name": "Fake Hotel", "language": "en", "time_zone": "Asia/Kolkata",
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
    cl.cookies.set("hk_session", f"{hotel['admin']}.9999999999.forged", domain="testserver.local")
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
    r = client().get("/api/v1/auth/pin-users", params={"hotel": str(hotel["id"]), "device": dev("phone-1")})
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
        assert pin_login(cl, hotel["staff"], pin="000000").status_code == 401
    r = pin_login(cl, hotel["staff"], pin="000000")
    assert r.status_code == 423
    assert r.json()["code"] == "PIN_LOCKED"
    assert r.json()["message"] == "Locked after wrong PINs. Try later or ask your supervisor."
    # Locked: even the right PIN, from another phone, is refused.
    assert pin_login(cl, hotel["staff"], device="phone-2").status_code == 423
    rows = audit(hotel["staff"])
    assert [a for a, _, _ in rows] == ["pin_failed"] * 5 + ["pin_locked"]
    assert all(f'"device": "{dev("phone-1")}"' in after for _, _, after in rows)
    assert not any(PIN in after or "000000" in after for _, _, after in rows)


def test_five_wrong_pins_on_one_phone_lock_that_phone(hotel):
    cl, device = client(), f"phone-{uuid.uuid4().hex[:8]}"
    for user in ("staff", "staff", "staff", "maintenance", "maintenance"):
        assert pin_login(cl, hotel[user], pin="000000", device=device).status_code == 401
    # Neither person is locked, but the phone is.
    assert pin_login(cl, hotel["staff"], device=device).status_code == 423
    assert pin_login(cl, hotel["staff"], device="another-phone").status_code == 200


def test_right_pin_resets_the_wrong_count(hotel):
    cl = client()
    for _ in range(4):
        pin_login(cl, hotel["staff"], pin="000000", device="phone-a")
    assert pin_login(cl, hotel["staff"], device="phone-b").status_code == 200
    assert pin_login(cl, hotel["staff"], pin="000000", device="phone-c").status_code == 401  # not locked


@pytest.mark.parametrize("role", ["manager", "supervisor", "admin"])
def test_pin_reset_by_allowed_roles_unlocks_and_is_audited(hotel, role):
    cl = client()
    for _ in range(5):
        pin_login(cl, hotel["staff"], pin="000000", device=f"phone-{role}")
    boss = login(hotel[role])
    r = boss.post("/api/v1/auth/pin-reset", json={"user_id": str(hotel["staff"]), "new_pin": "739512"})
    assert r.status_code == 204
    assert pin_login(client(), hotel["staff"], pin="739512", device="fresh-phone").status_code == 200
    action, actor, after = audit(hotel["staff"])[-1]
    assert (action, actor) == ("pin_reset", str(hotel[role]))
    assert "739512" not in after


def test_pin_reset_refused_for_front_desk_and_staff(hotel):
    body = {"user_id": str(hotel["maintenance"]), "new_pin": "739512"}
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
    r = login(hotel["manager"]).post("/api/v1/auth/pin-reset", json={"user_id": str(target), "new_pin": "739512"})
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


def test_no_login_mode_is_off_by_default(hotel):
    cl = client()
    assert auth.NO_LOGIN == "" and cl.get("/api/v1/auth/people").json() == []


def test_no_login_mode_opens_one_hotel_only(hotel, monkeypatch):
    with owner().begin() as c:
        other = add(c, "hotels", name="Other Hotel", time_zone="Asia/Kolkata")
        stranger = add(c, "users", hotel_id=other, role_id=add(c, "roles", hotel_id=other, name="staff"), display_name="Stranger")
        c.execute(text("UPDATE users SET is_active = false WHERE id = :i"), {"i": hotel["maintenance"]})
    monkeypatch.setattr(auth, "NO_LOGIN", email(hotel["manager"]))
    cl = client()
    names = [p["display_name"] for p in cl.get("/api/v1/auth/people").json()]
    assert names == ["Fake manager", "Fake supervisor", "Fake front_desk", "Fake admin", "Fake staff"]
    assert stranger and all(set(p) == {"user_id", "display_name", "role"} for p in cl.get("/api/v1/auth/people").json())
    # a name alone opens nothing: a PIN or a password is still needed
    assert cl.post("/api/v1/auth/pick", json={"user_id": str(hotel["staff"])}).status_code in (404, 405)
    assert pin_login(cl, hotel["staff"], "000000").status_code == 401 and cl.get("/api/v1/auth/me").status_code == 401
    assert pin_login(cl, hotel["staff"]).status_code == 200



PUBLIC = {
    "/api/v1/health", "/api/v1/auth/login", "/api/v1/auth/signup", "/api/v1/auth/pin-users", "/api/v1/auth/pin-login",
    "/api/v1/auth/people", "/api/v1/guest/rooms",  # only answer when HK_NO_LOGIN is set
    "/api/v1/guest/room", "/api/v1/guest/requests", "/api/v1/guest/green",  # the room's QR token is the key
    "/api/v1/website/requests",  # POST is for visitors; the GET check is in test_website_api.py
    "/api/v1/website/hotel", "/api/v1/website/prices", "/api/v1/website/booking", "/api/v1/website/booking/cancel", "/api/v1/website/booking/find",  # name and contact details; price list; the guest's private code is the key
    "/api/v1/website/free",  # for visitors: says which room types are free, never how many or which rooms
}  # fmt: skip


def test_every_route_has_permission_check():
    """API_SPEC §2.3: one shared check on every route. A new route without it fails here."""

    def checked(dep):
        return getattr(dep.call, "roles", None) is not None or any(checked(d) for d in dep.dependencies)

    # FastAPI keeps an included router as one entry: look inside it, or only /health is checked.
    flat = [r for x in main.app.routes for r in (x.original_router.routes if hasattr(x, "original_router") else [x])]
    routes = [r for r in flat if isinstance(r, APIRoute) and r.path.startswith("/api/v1")]
    missing = [r.path for r in routes if r.path not in PUBLIC and not checked(r.dependant)]
    assert len(routes) > 50 and missing == []


# Step 1 fix 1: the public sample key, or a short key, must never sign logins.
@pytest.mark.parametrize("value", ["fake-local-session-secret-change-me", "short-key", "x" * 31])
def test_sample_or_short_session_secret_is_refused(value):
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        auth.load_secret(value)


def test_long_session_secret_is_used_and_empty_makes_a_random_one():
    good = "a" * 64
    assert auth.load_secret(good) == good.encode()
    one, two = auth.load_secret(""), auth.load_secret("")
    assert len(one) == 64 and one != two


# Step 1 fix 2: each lock lasts twice as long (5, 10, 20 ... minutes, at most 30 minutes); the count does not go back to 0.
def lock_minutes(user_id):
    with owner().connect() as c:
        sql = "SELECT failed_pin_count, round(extract(epoch FROM locked_until - now()) / 60) FROM users WHERE id = :i"
        return tuple(c.execute(text(sql), {"i": user_id}).one())


def unlock_clock(user_id):
    with owner().begin() as c:  # pretend the lock time has passed
        c.execute(text("UPDATE users SET locked_until = now() - interval '1 second' WHERE id = :i"), {"i": user_id})


def test_each_lock_lasts_twice_as_long_until_a_right_pin(hotel):
    cl = client()
    for minutes in (5, 10, 20):
        for n in range(5):  # a new phone each time, so only the per-person lock counts
            r = pin_login(cl, hotel["staff"], pin="000000", device=f"p-{minutes}-{n}")
        assert r.status_code == 423
        assert lock_minutes(hotel["staff"])[1] == minutes
        unlock_clock(hotel["staff"])
    assert lock_minutes(hotel["staff"])[0] == 15
    assert pin_login(cl, hotel["staff"], device="ok").status_code == 200
    assert lock_minutes(hotel["staff"])[0] == 0  # a right PIN starts again at 5 minutes


def test_lock_is_never_longer_than_30_minutes(hotel):
    with owner().begin() as c:
        c.execute(text("UPDATE users SET failed_pin_count = 99 WHERE id = :i"), {"i": hotel["staff"]})
    assert pin_login(client(), hotel["staff"], pin="000000").status_code == 423
    assert lock_minutes(hotel["staff"]) == (100, 30)


@pytest.mark.parametrize("device", ["phone-1", "A" * 32, "0" * 31, "0" * 33, "g" * 32])
def test_phone_id_must_be_32_hex_characters(hotel, device):
    body = {"user_id": str(hotel["staff"]), "pin": PIN, "device": device}
    assert client().post("/api/v1/auth/pin-login", json=body).status_code == 400
    params = {"hotel": str(hotel["id"]), "device": device}
    assert client().get("/api/v1/auth/pin-users", params=params).status_code == 400


def test_old_cookie_stops_working_after_logout(hotel):
    cl = login(hotel["supervisor"])
    old = cl.cookies.get("hk_session")
    assert cl.post("/api/v1/auth/logout").status_code == 204
    thief = client()  # someone who copied the cookie before the logout
    thief.cookies.set("hk_session", old, domain="testserver.local")
    assert thief.get("/api/v1/auth/me").status_code == 401


def test_old_phone_login_stops_working_after_pin_reset(hotel):
    phone = client()
    assert pin_login(phone, hotel["staff"]).status_code == 200
    r = login(hotel["supervisor"]).post("/api/v1/auth/pin-reset", json={"user_id": str(hotel["staff"]), "new_pin": "739512"})
    assert r.status_code == 204
    assert phone.get("/api/v1/auth/me").status_code == 401


def test_turned_off_then_on_again_does_not_bring_old_logins_back(hotel):
    cl = login(hotel["manager"])
    admin = login(hotel["admin"])
    assert admin.post(f"/api/v1/admin/users/{hotel['manager']}", json={"is_active": False}).status_code == 200
    assert admin.post(f"/api/v1/admin/users/{hotel['manager']}", json={"is_active": True}).status_code == 200
    assert cl.get("/api/v1/auth/me").status_code == 401
    assert login(hotel["manager"]).get("/api/v1/auth/me").status_code == 200


# Security review 2: wrong passwords lock too; a strange cookie is a 401, not a crash.
def test_five_wrong_passwords_lock_the_login_for_5_minutes(hotel):
    cl, mail = client(), email(hotel["manager"])
    for _ in range(5):
        assert cl.post("/api/v1/auth/login", json={"email": mail, "password": "wrong-pass"}).status_code == 401
    r = cl.post("/api/v1/auth/login", json={"email": mail, "password": PASSWORD})  # even the right one waits
    assert r.status_code == 429 and r.json()["code"] == "LOGIN_LOCKED"
    assert [a for a, _, _ in audit(hotel["manager"])].count("login_failed") == 5
    with owner().begin() as c:  # pretend the 5 minutes have passed
        c.execute(text("UPDATE audit_log SET at = at - interval '6 minutes' WHERE row_id = :i"), {"i": hotel["manager"]})
    assert cl.post("/api/v1/auth/login", json={"email": mail, "password": PASSWORD}).status_code == 200


def test_pin_must_be_6_digits(hotel):
    for bad in ("4821", "٤٨٢١٥٩"):  # too short; digits, but not 0-9
        assert pin_login(client(), hotel["staff"], pin=bad).status_code == 400


def test_a_login_with_a_nul_character_is_bad_input():
    for bad in ({"email": "a\x00@example.test"}, {"password": "a\x00b"}):
        assert client().post("/api/v1/auth/login", json={"email": "a@example.test", "password": PASSWORD} | bad).status_code == 400


def test_non_ascii_cookie_is_refused_not_a_crash():
    # The test client cannot send such a cookie, but a browser can; compare_digest raises TypeError on it.
    assert auth.session_user(f"{uuid.uuid4()}.0.9999999999.\u00e9") is None


def test_changes_from_another_site_are_refused_and_headers_are_set(hotel):
    cl = login(hotel["manager"])
    for site in ("cross-site", "same-site"):
        r = cl.post("/api/v1/auth/logout", headers={"Sec-Fetch-Site": site})
        assert r.status_code == 403 and r.json()["code"] == "CROSS_SITE"
    assert cl.get("/api/v1/auth/me").status_code == 200  # the refused logout did nothing
    assert cl.get("/api/v1/auth/me", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200  # reading is fine
    r = cl.post("/api/v1/auth/logout", headers={"Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 204
    assert r.headers["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_a_huge_request_is_refused_before_login():
    r = client().post("/api/v1/auth/login", content=b"x" * (65 * 1024), headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and r.json()["code"] == "TOO_BIG"


def test_login_returns_the_tab_token_in_a_header(hotel):
    r = client().post("/api/v1/auth/login", json={"email": email(hotel["manager"]), "password": PASSWORD})
    assert r.status_code == 200
    token = r.headers.get("x-hk-session")
    assert token and token.startswith(f"{hotel['manager']}.")


def test_pin_login_returns_the_tab_token(hotel):
    r = pin_login(client(), hotel["staff"])
    assert r.status_code == 200
    assert r.headers.get("x-hk-session")


def test_header_session_works_without_any_cookie(hotel):
    cl = client()
    token = cl.post("/api/v1/auth/login", json={"email": email(hotel["manager"]), "password": PASSWORD}).headers.get(
        "x-hk-session"
    )
    other = client()
    assert other.get("/api/v1/auth/me", headers={"X-HK-Session": token}).json()["role"] == "manager"


def test_header_takes_precedence_over_the_shared_cookie(hotel):
    """The tester's case: two people log in on two tabs of one browser — one shared cookie jar,
    but each tab keeps its own login through its sessionStorage token sent as a header."""
    cl = client()
    manager_token = cl.post(
        "/api/v1/auth/login", json={"email": email(hotel["manager"]), "password": PASSWORD}
    ).headers.get("x-hk-session")
    cl.post("/api/v1/auth/login", json={"email": email(hotel["admin"]), "password": PASSWORD})
    assert cl.get("/api/v1/auth/me").json()["role"] == "admin"  # the cookie alone says admin
    assert cl.get("/api/v1/auth/me", headers={"X-HK-Session": manager_token}).json()["role"] == "manager"


def test_invalid_header_is_not_healed_by_the_cookie(hotel):
    cl = client()
    cl.post("/api/v1/auth/login", json={"email": email(hotel["manager"]), "password": PASSWORD})
    assert cl.get("/api/v1/auth/me", headers={"X-HK-Session": "nobody.0.0.bad"}).status_code == 401
