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
SESSION_SECONDS = 12 * 3600  # D-010
SECRET = os.environ.get("SESSION_SECRET", "").encode()
if not SECRET:
    SECRET = secrets.token_hex(32).encode()
    log.warning("session_secret_missing", note="random key made; everyone is logged out on restart")

WEB_ROLES = ("manager", "supervisor", "front_desk", "admin")
PHONE_ROLES = ("staff", "maintenance")
ALL_ROLES = WEB_ROLES + PHONE_ROLES
MAX_WRONG_PINS = 5
LOCK = "5 minutes"
PIN = r"^\d{4,6}$"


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
    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class PinLoginIn(BaseModel):
    user_id: uuid.UUID
    pin: str = Field(pattern=PIN)
    device: str = Field(min_length=1, max_length=64)


class PinResetIn(BaseModel):
    user_id: uuid.UUID
    new_pin: str = Field(pattern=PIN)


class PinUser(BaseModel):
    user_id: uuid.UUID
    display_name: str


ME_SQL = """
    SELECT u.id AS user_id, u.display_name, r.name AS role, h.id AS hotel_id, h.name AS hotel_name,
           coalesce(h.settings->>'language', 'en') AS language
    FROM users u JOIN roles r ON r.id = u.role_id JOIN hotels h ON h.id = u.hotel_id
    WHERE u.id = :i AND u.is_active
"""


def sign(value: str) -> str:
    return hmac.new(SECRET, value.encode(), hashlib.sha256).hexdigest()


def start_session(response: Response, user_id) -> None:
    value = f"{user_id}.{int(time.time()) + SESSION_SECONDS}"
    response.set_cookie(
        COOKIE, f"{value}.{sign(value)}", max_age=SESSION_SECONDS, httponly=True, secure=True, samesite="strict"
    )


def session_user(token: str | None):
    """The user id in a valid, unexpired cookie, else None."""
    try:
        user_id, exp, sig = token.rsplit(".", 2)
        if hmac.compare_digest(sig, sign(f"{user_id}.{exp}")) and int(exp) > time.time():
            return uuid.UUID(user_id)
    except (AttributeError, ValueError):
        pass
    return None


def require(*roles):
    """The one role check every non-public route uses (API_SPEC §2.3). 401 not logged in, 403 wrong role."""

    def check(hk_session: str | None = Cookie(None)) -> Me:
        user_id = session_user(hk_session)
        row = None
        if user_id:
            with engine().begin() as c:
                set_hotel(c, hotel_of(c, "user", user_id))
                row = c.execute(text(ME_SQL), {"i": user_id}).mappings().first()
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


@router.post("/login")
def login(body: LoginIn, response: Response) -> Me:
    with engine().begin() as c:
        set_hotel(c, hotel_of(c, "email", body.email))
        row = c.execute(
            text("""SELECT u.id, u.password_hash FROM users u JOIN roles r ON r.id = u.role_id
                    WHERE lower(u.email) = lower(:e) AND u.is_active AND r.name = ANY(:roles)"""),
            {"e": body.email, "roles": list(WEB_ROLES)},
        ).first()
        ok = verify(row.password_hash if row and row.password_hash else DUMMY, body.password) and row
        if not ok or not row.password_hash:
            raise fail(401, "INVALID_LOGIN", "Wrong email or password.")
        c.execute(text("UPDATE users SET last_login_at = now() WHERE id = :i"), {"i": row.id})
        me = Me(**c.execute(text(ME_SQL), {"i": row.id}).mappings().one())
    start_session(response, row.id)
    return me


@router.get("/pin-users")
def pin_users(hotel: uuid.UUID, device: str = Query(min_length=1, max_length=64)) -> list[PinUser]:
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
    locked = fail(423, "PIN_LOCKED", "Locked for 5 minutes. Ask your supervisor.")
    with engine().begin() as c:
        set_hotel(c, hotel_of(c, "user", body.user_id))
        # FOR UPDATE: two tries at once cannot both read the same wrong count.
        user = c.execute(
            text("""SELECT u.id, u.hotel_id, u.pin_hash, u.locked_until > now() AS locked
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
            if count < MAX_WRONG_PINS:
                c.commit()
                raise fail(401, "INVALID_PIN", "Wrong PIN.")
            c.execute(
                text(f"""UPDATE users SET failed_pin_count = 0, locked_until = now() + interval '{LOCK}'
                         WHERE id = :i"""),
                {"i": user.id},
            )
            audit(c, user.hotel_id, "pin_locked", user.id, {"device": body.device})
            log.warning("pin_locked", user_id=str(user.id))
            c.commit()
            raise locked
        c.execute(
            text("UPDATE users SET failed_pin_count = 0, last_login_at = now() WHERE id = :i"), {"i": user.id}
        )
        me = Me(**c.execute(text(ME_SQL), {"i": user.id}).mappings().one())
    start_session(response, user.id)
    return me


@router.post("/logout", status_code=204)
def logout(response: Response, me: Me = Depends(require(*ALL_ROLES))) -> None:
    # ponytail: deletes the cookie in this browser only; add a session table if stolen cookies matter (D-010).
    response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict")


@router.get("/me")
def me(me: Me = Depends(require(*ALL_ROLES))) -> Me:
    return me


@router.post("/pin-reset", status_code=204)
def pin_reset(body: PinResetIn, me: Me = Depends(require("manager", "supervisor", "admin"))) -> None:
    """PI-25 (D-007). Only a phone user of the same hotel; anything else is 404 (API_SPEC: other hotel = 404)."""
    with hotel_tx(me.hotel_id) as c:
        done = c.execute(
            text("""UPDATE users u SET pin_hash = :p, failed_pin_count = 0, locked_until = NULL,
                        updated_at = now(), updated_by = :by
                    FROM roles r WHERE r.id = u.role_id AND u.id = :i AND u.hotel_id = :h AND r.name = ANY(:roles)
                    RETURNING u.id"""),
            {"p": ph.hash(body.new_pin), "by": str(me.user_id), "i": body.user_id, "h": me.hotel_id,
             "roles": list(PHONE_ROLES)},
        ).first()  # fmt: skip
        if not done:
            raise fail(404, "NOT_FOUND", "User not found.")
        audit(c, me.hotel_id, "pin_reset", body.user_id, {"unlocked": True}, "user", str(me.user_id))
