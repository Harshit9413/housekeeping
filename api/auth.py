"""Login (P1-T05): web password, phone PIN with lock, PIN reset, one shared role check.

Rules: PERMISSIONS §4.1–4.4, API_SPEC §3.1, choices in DECISIONS D-010.
Never log or audit a password or a PIN.
"""

import hashlib
import hmac
import json
import os
import secrets
import time
import uuid

import structlog
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from db import engine, hotel_tx, set_hotel

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1/auth")

# Argon2id, 19 MiB, 2 passes, 1 lane (PERMISSIONS §4.3, OWASP).
ph = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
DUMMY = ph.hash("not-a-real-password")  # checked when the email is unknown, so timing does not leak it

COOKIE = "hk_session"
# Demo on your local network over plain http only: HK_COOKIE_SECURE=0 in .env. Default 1 (https or 127.0.0.1 only).
COOKIE_SECURE = os.environ.get("HK_COOKIE_SECURE", "1") != "0"
SESSION_SECONDS = 12 * 3600  # D-010
# Demo without logins: the email of any active web user of the one hotel to open. Empty (default) = normal login.
# When set, anyone who can reach the app can act as any person of that hotel, Admin too.
NO_LOGIN = os.environ.get("HK_NO_LOGIN", "").strip()


def load_secret(value: str) -> bytes:
    """The cookie-signing key. Empty: a random one (D-010). The public sample value or a short key: refuse to start."""
    if not value:
        log.warning("session_secret_missing", note="random key made; everyone is logged out on restart")
        return secrets.token_hex(32).encode()
    if len(value) < 32 or "change-me" in value:
        raise RuntimeError("SESSION_SECRET is the sample value or under 32 characters. Put a long random value in .env.")
    return value.encode()


SECRET = load_secret(os.environ.get("SESSION_SECRET", ""))

WEB_ROLES = ("manager", "supervisor", "front_desk", "admin")
PHONE_ROLES = ("staff", "maintenance")
ALL_ROLES = WEB_ROLES + PHONE_ROLES
MAX_WRONG_PINS = 5
LOCK = "5 minutes"
NO_NUL = r"^[^\x00]*$"  # PostgreSQL cannot store a zero byte
PIN = r"^[0-9]{6}$"  # 6 digits: 1 in a million per guess, so a short lock is enough
DEVICE = r"^[0-9a-f]{32}$"  # the random id PinLogin.tsx keeps per phone
# Short on purpose: anyone with the hotel id can make wrong tries, and a long lock would let them
# keep every cleaner locked out of their phone.
MAX_LOCK_MINUTES = 30


def fail(status, code, message):
    return HTTPException(status, {"code": code, "message": message})


class Me(BaseModel):
    user_id: uuid.UUID
    display_name: str
    role: str
    hotel_id: uuid.UUID
    hotel_name: str
    language: str


class LoginIn(BaseModel):
    email: str = Field(max_length=254, pattern=NO_NUL)
    password: str = Field(max_length=1024, pattern=NO_NUL)


class PinLoginIn(BaseModel):
    user_id: uuid.UUID
    pin: str = Field(pattern=PIN)
    device: str = Field(pattern=DEVICE)


class PinResetIn(BaseModel):
    user_id: uuid.UUID
    new_pin: str = Field(pattern=PIN)


class PinUser(BaseModel):
    user_id: uuid.UUID
    display_name: str


class Person(PinUser):
    role: str


class PickIn(BaseModel):
    user_id: uuid.UUID


ME_SQL = """
    SELECT u.id AS user_id, u.display_name, r.name AS role, h.id AS hotel_id, h.name AS hotel_name,
           coalesce(h.settings->>'language', 'en') AS language
    FROM users u JOIN roles r ON r.id = u.role_id JOIN hotels h ON h.id = u.hotel_id
    WHERE u.id = :i AND u.is_active
"""


def sign(value: str) -> str:
    return hmac.new(SECRET, value.encode(), hashlib.sha256).hexdigest()


def start_session(response: Response, user_id, version: int) -> None:
    # version = users.session_version: raising it ends every cookie made before.
    value = f"{user_id}.{version}.{int(time.time()) + SESSION_SECONDS}"
    response.set_cookie(
        COOKIE, f"{value}.{sign(value)}", max_age=SESSION_SECONDS, httponly=True, secure=COOKIE_SECURE, samesite="strict"
    )


def session_user(token: str | None):
    """(user id, session version) of a valid, unexpired cookie, else None."""
    try:
        user_id, version, exp, sig = token.split(".")
        if hmac.compare_digest(sig, sign(f"{user_id}.{version}.{exp}")) and int(exp) > time.time():
            return uuid.UUID(user_id), int(version)
    except (AttributeError, ValueError, TypeError):  # TypeError: a non-ASCII cookie in compare_digest
        pass
    return None


def require(*roles):
    """The one role check every non-public route uses (API_SPEC §2.3). 401 not logged in, 403 wrong role."""

    def check(hk_session: str | None = Cookie(None)) -> Me:
        session = session_user(hk_session)
        row = None
        if session:
            user_id, version = session
            with engine().begin() as c:
                set_hotel(c, hotel_of(c, "user", user_id))
                row = c.execute(text(ME_SQL + " AND u.session_version = :v"), {"i": user_id, "v": version}).mappings().first()
        if not row:
            raise fail(401, "NOT_LOGGED_IN", "Please log in.")
        if row["role"] not in roles:
            raise fail(403, "FORBIDDEN", "Your role cannot do this.")
        return Me(**row)

    check.roles = roles
    return check


def hotel_of(c, kind: str, value):
    """The hotel of an active user, found before the hotel wall is set (owner-run DB function, P1-T06)."""
    return c.execute(text(f"SELECT hotel_of_{kind}(:v)"), {"v": value}).scalar()


def verify(hash_: str, secret: str) -> bool:
    try:
        return ph.verify(hash_, secret)
    except (VerificationError, InvalidHashError):
        return False


def audit(c, hotel_id, action, user_id, after, actor_type="system", actor_id="auth", *, table="users", before=None):
    c.execute(
        text("""INSERT INTO audit_log (hotel_id, actor_type, actor_id, action, table_name, row_id, before, after,
                                       created_by, updated_by)
                VALUES (:h, :t, :a, :act, :tb, :u, CAST(:before AS jsonb), CAST(:after AS jsonb), :by, :by)"""),
        {"h": hotel_id, "t": actor_type, "a": actor_id, "act": action, "tb": table, "u": user_id,
         "before": None if before is None else json.dumps(before, default=str),
         "after": json.dumps(after, default=str), "by": actor_id if actor_type == "user" else "system"},
    )  # fmt: skip


def recent(c, action, user_id) -> int:
    """How many times `action` happened to this user in the last 5 minutes (audit_log)."""
    return c.execute(
        text(f"SELECT count(*) FROM audit_log WHERE action = :a AND row_id = :u AND at > now() - interval '{LOCK}'"),
        {"a": action, "u": user_id},
    ).scalar_one()


@router.post("/login")
def login(body: LoginIn, response: Response) -> Me:
    with engine().begin() as c:
        set_hotel(c, hotel_of(c, "email", body.email))
        row = c.execute(
            text("""SELECT u.id, u.hotel_id, u.password_hash, u.session_version FROM users u JOIN roles r ON r.id = u.role_id
                    WHERE lower(u.email) = lower(:e) AND u.is_active AND r.name = ANY(:roles)"""),
            {"e": body.email, "roles": list(WEB_ROLES)},
        ).first()
        if row and recent(c, "login_failed", row.id) >= MAX_WRONG_PINS:
            raise fail(429, "LOGIN_LOCKED", "Too many wrong tries. Wait 5 minutes and try again.")
        ok = verify(row.password_hash if row and row.password_hash else DUMMY, body.password) and row
        if not ok or not row.password_hash:
            if row:  # an unknown email has no hotel to note it in
                audit(c, row.hotel_id, "login_failed", row.id, {})
                c.commit()
            raise fail(401, "INVALID_LOGIN", "Wrong email or password.")
        c.execute(text("UPDATE users SET last_login_at = now() WHERE id = :i"), {"i": row.id})
        me = Me(**c.execute(text(ME_SQL), {"i": row.id}).mappings().one())
    start_session(response, row.id, row.session_version)
    return me


def open_hotel(c):
    """The hotel open without logins, or None when logins are on."""
    return hotel_of(c, "email", NO_LOGIN) if NO_LOGIN else None


@router.get("/people")
def people() -> list[Person]:
    """No-login demo: the names to pick from. Empty = logins are on."""
    with engine().begin() as c:
        hotel = open_hotel(c)
        if not hotel:
            return []
        set_hotel(c, hotel)
        rows = c.execute(
            text("""SELECT u.id AS user_id, u.display_name, r.name AS role FROM users u JOIN roles r ON r.id = u.role_id
                    WHERE u.hotel_id = :h AND u.is_active AND r.name = ANY(:roles)
                    ORDER BY array_position(:roles, r.name::text), u.display_name"""),
            {"h": hotel, "roles": list(ALL_ROLES)},
        ).mappings()
        return [Person(**r) for r in rows]


@router.post("/pick")
def pick(body: PickIn, response: Response) -> Me:
    """No-login demo: become this person. 404 when logins are on, or for a person of another hotel."""
    with engine().begin() as c:
        hotel = open_hotel(c)
        row = None
        if hotel:
            set_hotel(c, hotel)
            row = c.execute(
                text("""UPDATE users SET last_login_at = now() WHERE id = :i AND hotel_id = :h AND is_active
                        RETURNING id, session_version"""),
                {"i": body.user_id, "h": hotel},
            ).first()
        if not row:
            raise fail(404, "NOT_FOUND", "User not found.")
        me = Me(**c.execute(text(ME_SQL), {"i": row.id}).mappings().one())
    start_session(response, row.id, row.session_version)
    return me


@router.get("/pin-users")
def pin_users(hotel: uuid.UUID, device: str = Query(pattern=DEVICE)) -> list[PinUser]:
    """First names for the phone's login list (D-010: phone tied to a hotel by id; no PINs here)."""
    with hotel_tx(hotel) as c:
        rows = c.execute(
            text("""SELECT u.id AS user_id, u.display_name FROM users u JOIN roles r ON r.id = u.role_id
                    WHERE u.hotel_id = :h AND u.is_active AND u.pin_hash IS NOT NULL AND r.name = ANY(:roles)
                    ORDER BY u.display_name"""),
            {"h": hotel, "roles": list(PHONE_ROLES)},
        ).mappings()
        return [PinUser(**r) for r in rows]


@router.post("/pin-login")
def pin_login(body: PinLoginIn, response: Response) -> Me:
    locked = fail(423, "PIN_LOCKED", "Locked after wrong PINs. Try later or ask your supervisor.")
    with engine().begin() as c:
        set_hotel(c, hotel_of(c, "user", body.user_id))
        # FOR UPDATE: two tries at once cannot both read the same wrong count.
        user = c.execute(
            text("""SELECT u.id, u.hotel_id, u.pin_hash, u.session_version, u.locked_until > now() AS locked
                    FROM users u JOIN roles r ON r.id = u.role_id
                    WHERE u.id = :i AND u.is_active AND r.name = ANY(:roles) FOR UPDATE OF u"""),
            {"i": body.user_id, "roles": list(PHONE_ROLES)},
        ).first()
        if not user or not user.pin_hash:
            raise fail(401, "INVALID_PIN", "Wrong PIN.")
        if user.locked:
            raise locked
        device_fails = c.execute(
            text(f"""SELECT count(*) FROM audit_log WHERE hotel_id = :h AND action = 'pin_failed'
                     AND after->>'device' = :d AND at > now() - interval '{LOCK}'"""),
            {"h": user.hotel_id, "d": body.device},
        ).scalar_one()
        if device_fails >= MAX_WRONG_PINS:
            raise locked
        if not verify(user.pin_hash, body.pin):
            count = c.execute(
                text("""UPDATE users SET failed_pin_count = failed_pin_count + 1, updated_at = now(),
                        updated_by = 'system' WHERE id = :i RETURNING failed_pin_count"""),
                {"i": user.id},
            ).scalar_one()
            audit(c, user.hotel_id, "pin_failed", user.id, {"device": body.device, "count": count})
            if count % MAX_WRONG_PINS:
                c.commit()
                raise fail(401, "INVALID_PIN", "Wrong PIN.")
            # Every 5th wrong PIN locks: 5 minutes, then twice as long each time, at most 30 minutes.
            # The count only goes back to 0 on a right PIN or a PIN reset, so guesses cannot restart.
            minutes = min(5 * 2 ** (count // MAX_WRONG_PINS - 1), MAX_LOCK_MINUTES)
            c.execute(
                text("UPDATE users SET locked_until = now() + make_interval(mins => :m) WHERE id = :i"),
                {"i": user.id, "m": minutes},
            )
            audit(c, user.hotel_id, "pin_locked", user.id, {"device": body.device, "minutes": minutes})
            log.warning("pin_locked", user_id=str(user.id))
            c.commit()
            raise locked
        c.execute(
            text("UPDATE users SET failed_pin_count = 0, last_login_at = now() WHERE id = :i"), {"i": user.id}
        )
        me = Me(**c.execute(text(ME_SQL), {"i": user.id}).mappings().one())
    start_session(response, user.id, user.session_version)
    return me


@router.post("/logout", status_code=204)
def logout(response: Response, me: Me = Depends(require(*ALL_ROLES))) -> None:
    """Ends this person's logins on every device, so a copied cookie stops working too."""
    with hotel_tx(me.hotel_id) as c:
        c.execute(text("UPDATE users SET session_version = session_version + 1 WHERE id = :i"), {"i": me.user_id})
    response.delete_cookie(COOKIE, httponly=True, secure=COOKIE_SECURE, samesite="strict")


@router.get("/me")
def me(me: Me = Depends(require(*ALL_ROLES))) -> Me:
    return me


@router.post("/pin-reset", status_code=204)
def pin_reset(body: PinResetIn, me: Me = Depends(require("manager", "supervisor", "admin"))) -> None:
    """PI-25 (D-007). Only a phone user of the same hotel; anything else is 404 (API_SPEC: other hotel = 404)."""
    with hotel_tx(me.hotel_id) as c:
        done = c.execute(
            text("""UPDATE users u SET pin_hash = :p, failed_pin_count = 0, locked_until = NULL,
                        session_version = session_version + 1, updated_at = now(), updated_by = :by
                    FROM roles r WHERE r.id = u.role_id AND u.id = :i AND u.hotel_id = :h AND r.name = ANY(:roles)
                    RETURNING u.id"""),
            {"p": ph.hash(body.new_pin), "by": str(me.user_id), "i": body.user_id, "h": me.hotel_id,
             "roles": list(PHONE_ROLES)},
        ).first()  # fmt: skip
        if not done:
            raise fail(404, "NOT_FOUND", "User not found.")
        audit(c, me.hotel_id, "pin_reset", body.user_id, {"unlocked": True}, "user", str(me.user_id))
