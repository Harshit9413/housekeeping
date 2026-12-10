"""P1-T07: fake demo data for 2 hotels (make seed). Fake names only, no real people (D-006 X3).

Runs as the table owner, like the migrations. Runs once: if the demo data is there, it changes nothing.
Passwords and PINs are random. They are printed once on screen (never logged, never saved) and
only their Argon2id hashes go into the database.
"""

import os
import secrets
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from argon2 import PasswordHasher
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from db.models import ROLES, AuditLog, Hotel, ReadinessRuleSet, Role, Room, Shift, Staff, User

BY = "system:seed"
ph = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)  # same settings as api.auth.ph

# (name, letter, floors). Hotel A: 50 rooms, 17 / 17 / 16 (PI-14). Hotel B: small, 5 rooms (D-016).
HOTELS = [
    ("Demo Hotel A", "a", [17, 17, 16], {"cleaner": 8, "maintenance": 2}),
    ("Demo Hotel B", "b", [5], {"cleaner": 1, "maintenance": 1}),
]
# role -> (staff kind, how they log in). Admin has no staff row: it is not a worker.
PEOPLE = {
    "manager": ("manager", "password"),
    "supervisor": ("supervisor", "password"),
    "front_desk": ("front_desk", "password"),
    "admin": (None, "password"),
    "staff": ("cleaner", "pin"),
    "maintenance": ("maintenance", "pin"),
}
LABEL = {"front_desk": "Front Desk", "staff": "Cleaner"}
# P3 demo: every room starts with a guest in it (occupied, clean), so the manager's "Guest checked out"
# button has something to do. A few flags show on the cleaner's list (UI_SPEC E-01).
FLAGS = {"101": {"vip": True}, "102": {"early_arrival": True}, "103": {"late_checkout": True}}
CREDITS = 8  # rooms per cleaner per shift (1 task = 1 credit until PI-15)
# ponytail: one all-day shift per cleaner for 30 days from the seed day; a real rota comes LATER.
SHIFT_DAYS = 30


def seed(db: Session) -> list[tuple[str, str, str, str]]:
    """Adds both hotels. Returns (hotel, name, login, secret) for each person."""
    logins = []
    for name, letter, floors, counts in HOTELS:
        hotel = Hotel(name=name, time_zone="Asia/Kolkata", created_by=BY, updated_by=BY)
        db.add(hotel)
        db.flush()
        h = {"hotel_id": hotel.id, "created_by": BY, "updated_by": BY}
        db.add_all(
            Room(number=num, floor=f, occupancy="occupied", condition="clean", **FLAGS.get(num, {}), **h)
            for f, rooms in enumerate(floors, 1)
            for num in (f"{f}{n:02d}" for n in range(1, rooms + 1))
        )
        tz = ZoneInfo(hotel.time_zone)
        today = datetime.now(tz).date()
        for role_name in ROLES:
            role = Role(name=role_name, **h)
            db.add(role)
            db.flush()
            kind, how = PEOPLE[role_name]
            how_many = counts.get(kind, 1)
            for i in range(1, how_many + 1):
                label = LABEL.get(role_name, role_name.title())
                # Phone workers are always numbered (Cleaner A1); a role with many people too.
                person = f"{label} {letter.upper()}{i if how_many > 1 or how == 'pin' else ''}"
                if how == "password":
                    login = f"{role_name.replace('_', '.')}.{letter}@example.test"
                    secret = secrets.token_urlsafe(12)
                    user = User(role_id=role.id, display_name=person, email=login, password_hash=ph.hash(secret), **h)
                else:
                    secret = f"{secrets.randbelow(10**6):06d}"
                    user = User(role_id=role.id, display_name=person, pin_hash=ph.hash(secret), **h)
                db.add(user)
                db.flush()
                if how == "pin":  # phones pick the person from a list, then type the PIN
                    login = f"PIN, user id {user.id}"
                if kind:
                    worker = Staff(user_id=user.id, display_name=person, staff_kind=kind, **h)
                    if kind == "cleaner":
                        worker.max_credits_per_shift = CREDITS
                    db.add(worker)
                    db.flush()
                    if kind == "cleaner":
                        db.add_all(
                            Shift(staff_id=worker.id, shift_date=day, starts_at=datetime.combine(day, time.min, tz),
                                  ends_at=datetime.combine(day, time.max, tz), **h)
                            for day in (today + timedelta(d) for d in range(SHIFT_DAYS))
                        )  # fmt: skip
                logins.append((name, person, login, secret))
        db.add(ReadinessRuleSet(version=1, rules=dict.fromkeys(("R1", "R2", "R3", "R4", "R5", "R6"), True), **h))  # P2-T09
        db.add(ReadinessRuleSet(version=2, rules=dict.fromkeys(("R1", "R2", "R3", "R4", "R5", "R6"), True) | {"R2": False}, **h))  # P2-T13: no photos yet (D-025)
        db.add(AuditLog(actor_type="system", actor_id="seed", action="seeded", reason="make seed (P1-T07)", **h))
    return logins


def phone_links(db: Session) -> list[str]:
    """The setup link for each hotel's shared phones (D-010, P1-T09). It holds the hotel id only, no password.
    The id is low-risk, not secret: it shows that hotel's first names on the PIN screen (D-010)."""
    rows = db.execute(select(Hotel.name, Hotel.id).where(Hotel.name.in_([h[0] for h in HOTELS])).order_by(Hotel.name))
    # localhost works only on this computer (phone size in the browser). Real phones need HTTPS later (D-018).
    return ["Phone setup links (open on this computer, in phone view; real phones need HTTPS later, D-018):"] + [
        f"{name}: http://localhost:5173/?hotel={hotel_id}" for name, hotel_id in rows
    ]


def main() -> None:
    # Same login as the migrations (db/migrations/env.py). hide_parameters: no values in error text.
    url = os.environ.get("MIGRATE_DATABASE_URL") or os.environ.get("DATABASE_URL", "postgresql+psycopg://")
    names = [h[0] for h in HOTELS]
    start_over = "To start over: make down, then `docker compose down -v` (deletes ALL data), make up, make seed."
    with Session(create_engine(url, hide_parameters=True)) as db, db.begin():
        # ponytail: not safe if two seeds run at the same second; unique emails make the second one fail.
        found = len(db.scalars(select(Hotel.name).where(Hotel.name.in_(names)).distinct()).all())
        if found == len(names):
            print("Already seeded. Nothing changed.")
            print(start_over)
            print(*phone_links(db), sep="\n")
            return
        if found:
            raise SystemExit(f"Only part of the demo data is here. Nothing changed. {start_over}")
        logins = seed(db)
        links = phone_links(db)
    # Printed after the save, like the logins: never show links to hotels that were not saved.
    print(*links, sep="\n")
    print("Demo data added. Fake logins below. They are shown only this once: copy them now.")
    print("Keep them private: no screenshots, never run make seed in CI (automatic build checks).")
    for hotel, person, login, secret in logins:
        print(f"  {hotel} | {person:<16} | {login} | {secret}")


if __name__ == "__main__":
    main()
