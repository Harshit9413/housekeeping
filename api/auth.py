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
from typing import Annotated

import structlog
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from db import engine, hotel_tx, set_hotel

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1/auth")

# Argon2id, 19 MiB, 2 passes, 1 lane (PERMISSIONS §4.3, OWASP).
ph = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
DUMMY = ph.hash("not-a-real-password")  # checked when the email is unknown, so timing does not leak it

COOKIE = "hk_session"
# Demo on your local network over plain http only: HK_COOKIE_SECURE=0 in .env. Default 1 (https or 127.0.0.1 only).
COOKIE_SECURE = os.environ.get("HK_COOKIE_SECURE", "1") != "0"
SESSION_SECONDS = 24 * 3600  # 24 hours: owner's choice, 30 Dec 2026 (D-010 said 12)
# Demo names screen: the email of any active web user of the one hotel to open. Empty (default) = normal login.
# When set, the first page shows the names of everyone who works there. Each still needs a password or a PIN.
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
EMAIL = r"^[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+$"
MAX_WAITING = 20  # sign-ups waiting for the admin, per hotel
# A sign-up nobody ever approved. Sign-ups from before 0032 have a saved role that nobody chose: it does not count.
NEVER_ON = ("(u.created_by = 'signup' AND NOT u.is_active AND NOT EXISTS (SELECT 1 FROM audit_log al WHERE al.hotel_id = u.hotel_id "
            "AND al.row_id = u.id AND al.action = 'user_changed' AND al.after->>'is_active' = 'true'))")
# Declined: such a sign-up that an admin answered (updated_by, updated_at = who and when). Only Delete is left for it.
DECLINED = f"(u.updated_by <> 'signup' AND {NEVER_ON})"
# A sign-up nobody has answered yet. Approve, decline or any other change by an admin sets updated_by to that admin.
WAITING = "(u.created_by = 'signup' AND u.updated_by = 'signup' AND NOT u.is_active)"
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
    time_zone: str  # every date on the staff pages is shown in it


class LoginIn(BaseModel):
    email: str = Field(max_length=254, pattern=NO_NUL)
    password: str = Field(max_length=1024, pattern=NO_NUL)


NewPassword = Annotated[str, Field(min_length=10, max_length=1024, pattern=NO_NUL)]


# ponytail: the usual ones only; check a list of leaked passwords before real use
COMMON = {"password", "passwort", "passwd", "pass", "qwerty", "qwertyuiop", "qwertz", "asdfghjkl", "abc", "abcd", "abcdef", "abcdefg", "abcdefgh",
          "abcdefghi", "abcdefghij", "admin", "administrator", "welcome", "letmein", "iloveyou", "login", "hotel", "housekeeping", "manager", "test"}  # fmt: skip


def strong(password: str) -> None:
    """Refuses a password that is easy to guess: no letters, only letters, few different characters, or a common word
    with numbers around it (password123, P@ssw0rd2026). For every password a person picks; old ones keep working."""
    low = password.lower()
    word = "".join(ch for ch in low.strip("0123456789 .,!?#*-_+=").translate(str.maketrans("@0$13", "aosie")) if ch.isalpha())
    if not any(ch.isalpha() for ch in low) or low.isalpha() or len(set(low)) < 5 or word in COMMON:
        raise fail(400, "WEAK_PASSWORD", "This password is too easy to guess.")


class SignupIn(BaseModel):
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]*$")]
    email: str = Field(max_length=254, pattern=EMAIL)
    password: NewPassword


class PasswordIn(BaseModel):
    current: str = Field(max_length=1024, pattern=NO_NUL)
    new: NewPassword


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


ME_SQL = """
    SELECT u.id AS user_id, u.display_name, r.name AS role, h.id AS hotel_id, h.name AS hotel_name,
           coalesce(h.settings->>'language', 'en') AS language, h.time_zone
    FROM users u JOIN roles r ON r.id = u.role_id JOIN hotels h ON h.id = u.hotel_id
    WHERE u.id = :i AND u.is_active
"""


def sign(value: str) -> str:
    return hmac.new(SECRET, value.encode(), hashlib.sha256).hexdigest()


def start_session(response: Response, user_id, version: int) -> str:
    value = f"{user_id}.{version}.{int(time.time()) + SESSION_SECONDS}"
    token = f"{value}.{sign(value)}"
    response.set_cookie(
        COOKIE, token, max_age=SESSION_SECONDS, httponly=True, secure=COOKIE_SECURE, samesite="strict"
    )
    response.headers["X-HK-Session"] = token
    return token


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

    def check(
        hk_session: str | None = Cookie(None),
        x_hk_session: str | None = Header(None, alias="X-HK-Session"),
    ) -> Me:
        session = session_user(x_hk_session) if x_hk_session else session_user(hk_session)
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
    """The hotel with the names screen, or None when it is off."""
    return hotel_of(c, "email", NO_LOGIN) if NO_LOGIN else None


@router.post("/signup", status_code=202)
def signup(body: SignupIn) -> dict:
    """Management asks for an account. It is off until an admin picks the role and approves it (POST /admin/users/{id}).
    The answer is the same for an email that already has an account, so nobody can find out who works here."""
    strong(body.password)
    hash_ = ph.hash(body.password)
    try:
        with engine().begin() as c:
            hotel = open_hotel(c) or c.execute(text("SELECT hotel_of_website()")).scalar()
            if not hotel:
                raise fail(404, "NOT_FOUND", "There is no hotel yet.")
            set_hotel(c, hotel)
            c.execute(text("SELECT pg_advisory_xact_lock(hashtext('signup'), hashtext(:h))"), {"h": str(hotel)})
            # ponytail: one limit per hotel, so a stranger can fill the list. Limit per visitor before real use.
            if c.execute(text(f"SELECT count(*) FROM users u WHERE u.hotel_id = :h AND {WAITING}"), {"h": hotel}).scalar_one() >= MAX_WAITING:
                raise fail(429, "TOO_MANY", "Too many sign-ups are waiting. Ask your admin.")
            user_id = c.execute(  # no role: the admin picks it when they approve
                text("""INSERT INTO users (hotel_id, display_name, email, password_hash, is_active, created_by, updated_by)
                        VALUES (:h, :n, :e, :p, false, 'signup', 'signup') RETURNING id"""),
                {"h": hotel, "n": body.display_name, "e": body.email, "p": hash_},
            ).scalar_one()
            audit(c, hotel, "signup", user_id, {})
    except IntegrityError:
        log.info("signup_email_taken")
    return {"waiting": True}


@router.post("/password", status_code=204)
def change_password(body: PasswordIn, response: Response, me: Me = Depends(require(*WEB_ROLES))) -> None:
    """Your own password. Ends your logins on every other device. The current password is checked before anything is said about the new one."""
    with hotel_tx(me.hotel_id) as c:
        old = c.execute(text("SELECT password_hash FROM users WHERE id = :i FOR UPDATE"), {"i": me.user_id}).scalar()
        if recent(c, "login_failed", me.user_id) >= MAX_WRONG_PINS:
            raise fail(429, "LOGIN_LOCKED", "Too many wrong tries. Wait 5 minutes and try again.")
        if not old or not verify(old, body.current):
            audit(c, me.hotel_id, "login_failed", me.user_id, {})
            c.commit()
            raise fail(400, "WRONG_PASSWORD", "The current password is wrong.")
        if verify(old, body.new):
            raise fail(400, "SAME_PASSWORD", "Choose a password that is different from your current one.")
        strong(body.new)
        version = c.execute(
            text("""UPDATE users SET password_hash = :p, session_version = session_version + 1, updated_at = now(),
                    updated_by = :by WHERE id = :i RETURNING session_version"""),
            {"p": ph.hash(body.new), "by": str(me.user_id), "i": me.user_id},
        ).scalar_one()
        audit(c, me.hotel_id, "password_changed", me.user_id, {}, "user", str(me.user_id))
    start_session(response, me.user_id, version)


@router.get("/people")
def people() -> list[Person]:
    """The names screen. Empty = it is off."""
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
                        AND (u.is_active OR u.pin_hash IS NOT NULL) -- a deleted user has neither
                    RETURNING u.id"""),
            {"p": ph.hash(body.new_pin), "by": str(me.user_id), "i": body.user_id, "h": me.hotel_id,
             "roles": list(PHONE_ROLES)},
        ).first()  # fmt: skip
        if not done:
            raise fail(404, "NOT_FOUND", "User not found.")
        audit(c, me.hotel_id, "pin_reset", body.user_id, {"unlocked": True}, "user", str(me.user_id))
