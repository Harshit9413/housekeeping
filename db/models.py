"""Database tables (docs/DATA_MODEL.md §1, §3.1, §3.7). Plain SQLAlchemy 2 (X8).

Hotel separation with row-level security comes in P1-T06.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    Numeric,
    PrimaryKeyConstraint,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Fixed names for constraints, so migrations name them the same way every time.
NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s",
    "pk": "pk_%(table_name)s",
}

UTC_NOW = func.now()  # timestamptz columns store UTC (docs/ARCHITECTURE.md §6)


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class Audited:
    """DATA_MODEL §1 rules 2 and 4: UUID id + who/when columns on every table.

    created_by / updated_by: a user id, an agent name like 'agent:#4', or 'system'.
    No default, so every write must say who did it.
    """

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("uuidv7()"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=UTC_NOW)
    created_by: Mapped[str]
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=UTC_NOW)
    updated_by: Mapped[str]


class Hotel(Audited, Base):
    __tablename__ = "hotels"

    name: Mapped[str]
    time_zone: Mapped[str]
    pms_kind: Mapped[str | None]
    pms_writeback_as: Mapped[str] = mapped_column(server_default="clean")
    inspection_mode: Mapped[str | None]
    photo_keep_days: Mapped[int] = mapped_column(server_default="90")
    lost_item_hold_days: Mapped[int | None]
    settings: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))

    __table_args__ = (
        CheckConstraint(one_of("pms_writeback_as", ("clean", "inspected")), name="pms_writeback_as"),
    )


class HotelOwned(Audited):
    """DATA_MODEL §1 rule 1: hotel_id on every table except hotels."""

    hotel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("hotels.id"), index=True)


ROLES = ("manager", "supervisor", "front_desk", "staff", "maintenance", "admin")
STAFF_KINDS = ("cleaner", "maintenance", "supervisor", "front_desk", "manager")


class Role(HotelOwned, Base):
    __tablename__ = "roles"

    name: Mapped[str]
    description: Mapped[str | None]

    __table_args__ = (
        CheckConstraint(one_of("name", ROLES), name="name"),
        UniqueConstraint("hotel_id", "name"),
        UniqueConstraint("hotel_id", "id"),  # target for same-hotel foreign keys
    )


class User(HotelOwned, Base):
    __tablename__ = "users"

    role_id: Mapped[uuid.UUID | None]  # none = a sign-up nobody approved yet (0032)
    display_name: Mapped[str]
    email: Mapped[str | None]  # web login only
    password_hash: Mapped[str | None]  # web login only
    pin_hash: Mapped[str | None]  # phone login only
    failed_pin_count: Mapped[int] = mapped_column(server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(server_default="true")
    session_version: Mapped[int] = mapped_column(server_default="0")  # raised to end every login (migration 0013)

    __table_args__ = (
        # Same-hotel rule: a user can only have a role of its own hotel.
        ForeignKeyConstraint(["hotel_id", "role_id"], ["roles.hotel_id", "roles.id"]),
        UniqueConstraint("hotel_id", "id"),
        CheckConstraint("failed_pin_count >= 0", name="failed_pin_count"),
        CheckConstraint("role_id IS NOT NULL OR NOT is_active", name="role_when_on"),
    )


# One login email across all hotels, case ignored (D-009).
Index("uq_users_email_lower", func.lower(User.email), unique=True)


class Staff(HotelOwned, Base):
    __tablename__ = "staff"

    user_id: Mapped[uuid.UUID | None]
    display_name: Mapped[str]
    staff_kind: Mapped[str]
    max_credits_per_shift: Mapped[int | None]
    home_floor: Mapped[int | None]
    is_active: Mapped[bool] = mapped_column(server_default="true")

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "user_id"], ["users.hotel_id", "users.id"]),
        UniqueConstraint("hotel_id", "id"),
        CheckConstraint(one_of("staff_kind", STAFF_KINDS), name="staff_kind"),
    )


class Shift(HotelOwned, Base):
    __tablename__ = "shifts"

    staff_id: Mapped[uuid.UUID]
    shift_date: Mapped[date] = mapped_column(Date)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(server_default="planned")

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "staff_id"], ["staff.hotel_id", "staff.id"]),
        CheckConstraint(one_of("status", ("planned", "present", "absent")), name="status"),
        CheckConstraint("ends_at > starts_at", name="ends_after_starts"),
    )


class AuditLog(HotelOwned, Base):
    """Append-only (DATA_MODEL §1 rule 3). The app role gets INSERT/SELECT only in P1-T06."""

    __tablename__ = "audit_log"

    actor_type: Mapped[str]
    actor_id: Mapped[str]
    action: Mapped[str]
    table_name: Mapped[str | None]
    row_id: Mapped[uuid.UUID | None]
    before: Mapped[dict | None] = mapped_column(JSONB)  # masked
    after: Mapped[dict | None] = mapped_column(JSONB)  # masked
    reason: Mapped[str | None]
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=UTC_NOW)

    __table_args__ = (CheckConstraint(one_of("actor_type", ("user", "agent", "system")), name="actor_type"),)


OCCUPANCY = ("vacant", "occupied", "due_out", "arrival_today")
# 'ready' is not a condition: only agent #4 decides Ready (safety rule 3, P2-T13).
CONDITION = ("dirty", "pickup", "clean", "inspected", "out_of_order", "out_of_service")


class Room(HotelOwned, Base):
    """P1-T07: the room list. P2-T08 (simple POC): occupancy, condition and 6 flags (ROOM_STATES.md).

    Change them only with db.rooms.change_room, so every change gets a room_status_history row.
    """

    __tablename__ = "rooms"

    number: Mapped[str]
    floor: Mapped[int]
    room_type: Mapped[str] = mapped_column(server_default="standard")  # text until PI-15
    pms_room_ref: Mapped[str | None]
    version: Mapped[int] = mapped_column(server_default="1")  # goes up on every change (database skill rule 6)
    occupancy: Mapped[str] = mapped_column(server_default="vacant")
    condition: Mapped[str] = mapped_column(server_default="dirty")
    dnd: Mapped[bool] = mapped_column(server_default=text("false"))
    refused_service: Mapped[bool] = mapped_column(server_default=text("false"))
    make_up_room: Mapped[bool] = mapped_column(server_default=text("false"))
    late_checkout: Mapped[bool] = mapped_column(server_default=text("false"))
    early_arrival: Mapped[bool] = mapped_column(server_default=text("false"))
    vip: Mapped[bool] = mapped_column(server_default=text("false"))
    arrival_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # next guest expected (Step 2), no name
    green_on: Mapped[date | None]  # 0018: the hotel day the guest skipped cleaning (green option); counts only that day
    turned_off: Mapped[bool] = mapped_column(server_default=text("false"))  # 0031: by the admin; not used, but its history stays
    # The room's QR sticker code (0017): 122 random bits, never the room number. Admin can make a new one.
    guest_token: Mapped[str] = mapped_column(unique=True, server_default=text("replace(gen_random_uuid()::text, '-', '')"))

    __table_args__ = (
        CheckConstraint("guest_token ~ '^[0-9a-f]{32}$'", name="guest_token"),
        UniqueConstraint("hotel_id", "number"),
        UniqueConstraint("hotel_id", "id"),  # target for same-hotel foreign keys
        CheckConstraint("number <> '' AND number = btrim(number)", name="number"),  # no blank, no edge spaces
        CheckConstraint("version >= 1", name="version"),
        CheckConstraint(one_of("occupancy", OCCUPANCY), name="occupancy"),
        CheckConstraint(one_of("condition", CONDITION), name="condition"),
    )


class RoomStatusHistory(HotelOwned, Base):
    """P2-T08 (simple POC): one add-only row per room change, with who, why and the event behind it."""

    __tablename__ = "room_status_history"

    room_id: Mapped[uuid.UUID]
    from_condition: Mapped[str]
    to_condition: Mapped[str]
    from_occupancy: Mapped[str]
    to_occupancy: Mapped[str]
    changed_by_type: Mapped[str]
    changed_by: Mapped[str]
    reason: Mapped[str]
    event_id: Mapped[uuid.UUID | None]

    __table_args__ = (
        # Same-hotel rule: a row can only point at a room and an event of its own hotel.
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        ForeignKeyConstraint(["hotel_id", "event_id"], ["events_outbox.hotel_id", "events_outbox.id"]),
        CheckConstraint(one_of("changed_by_type", ("user", "agent", "orchestrator", "pms")), name="changed_by_type"),
        CheckConstraint("btrim(reason) <> '' AND btrim(changed_by) <> ''", name="not_empty"),
    )


# P2-T09: R1, R4, R5, R6 always true; R2, R3 true or false; no other keys. Same text as migration 0008.
RULES_SQL = (
    "jsonb_typeof(rules) = 'object'"
    " AND rules @> '{\"R1\": true, \"R4\": true, \"R5\": true, \"R6\": true}'"
    " AND rules ?& ARRAY['R2','R3'] AND jsonb_typeof(rules->'R2') = 'boolean' AND jsonb_typeof(rules->'R3') = 'boolean'"
    " AND rules - ARRAY['R1','R2','R3','R4','R5','R6'] = '{}'::jsonb"
)


class ReadinessRuleSet(HotelOwned, Base):
    """P2-T09 (simple POC): add-only, versioned readiness rules per hotel. The newest version is active."""

    __tablename__ = "readiness_rule_sets"

    version: Mapped[int]
    rules: Mapped[dict] = mapped_column(JSONB)

    __table_args__ = (
        UniqueConstraint("hotel_id", "version"),
        CheckConstraint("version >= 1", name="version"),
        CheckConstraint(RULES_SQL, name="rules"),
    )


class Task(HotelOwned, Base):
    """P2-T10 (simple POC): one open cleaning task per room. Only agent #4 may set status 'ready' (database trigger, 0009)."""
    # P3-T20: cleaning = the cleaner pressed Start; inspecting = the cleaner pressed Finish (migration 0012).

    __tablename__ = "tasks"

    room_id: Mapped[uuid.UUID]
    status: Mapped[str] = mapped_column(server_default="pending")
    priority: Mapped[int | None]  # set by agent #2 (P2-T11)
    priority_reason: Mapped[str | None]
    staff_id: Mapped[uuid.UUID | None]  # set by agent #1 (P2-T12)
    assign_reason: Mapped[str | None]

    __table_args__ = (
        # Same-hotel rule: a task can only point at a room and a staff member of its own hotel.
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        ForeignKeyConstraint(["hotel_id", "staff_id"], ["staff.hotel_id", "staff.id"]),
        CheckConstraint(one_of("status", ("pending", "assigned", "cleaning", "inspecting", "ready", "not_ready")), name="status"),
        # One open task per room (migration 0010).
        Index("uq_tasks_one_open_per_room", "hotel_id", "room_id", unique=True, postgresql_where=text("status <> 'ready'")),
        UniqueConstraint("hotel_id", "id"),  # target for same-hotel foreign keys (photos, 0015)
    )


class EventOutbox(HotelOwned, Base):
    """P2-T04 (simple POC, D-022): an event saved in the same step as its change. Payload holds IDs only."""

    __tablename__ = "events_outbox"

    event_name: Mapped[str]  # for example pms.checkout, room_ready (docs/EVENTS.md)
    payload: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    idempotency_key: Mapped[str]  # same key twice in one hotel = saved once
    status: Mapped[str] = mapped_column(server_default="pending")

    __table_args__ = (
        UniqueConstraint("hotel_id", "idempotency_key"),
        UniqueConstraint("hotel_id", "id"),  # P2-T07: target for same-hotel foreign keys
        CheckConstraint(one_of("status", ("pending", "sent", "failed")), name="status"),
        CheckConstraint("event_name <> '' AND idempotency_key <> ''", name="not_empty"),
    )


class Job(HotelOwned, Base):
    """P2-T05 (simple POC, D-023): background work in Postgres. Payload holds IDs only. No retries."""

    __tablename__ = "jobs"

    kind: Mapped[str]  # which handler runs it, for example room.check_ready
    payload: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    status: Mapped[str] = mapped_column(server_default="pending")

    __table_args__ = (
        CheckConstraint(one_of("status", ("pending", "done", "failed")), name="status"),
        CheckConstraint("kind <> ''", name="not_empty"),
    )


class AgentRun(HotelOwned, Base):
    """P2-T07 (simple POC): one add-only log row per finished agent run. Output holds IDs and numbers only."""

    __tablename__ = "agent_runs"

    agent_name: Mapped[str]  # for example agent:#4
    input_event_id: Mapped[uuid.UUID]
    status: Mapped[str]
    output: Mapped[dict] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    error_reason: Mapped[str | None]
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=UTC_NOW)

    __table_args__ = (
        # Same-hotel rule: a run can only point at an event of its own hotel.
        ForeignKeyConstraint(["hotel_id", "input_event_id"], ["events_outbox.hotel_id", "events_outbox.id"]),
        UniqueConstraint("hotel_id", "agent_name", "input_event_id"),  # the same agent never runs twice on one event
        CheckConstraint(one_of("status", ("ok", "needs_review", "error")), name="status"),
        CheckConstraint("agent_name <> ''", name="not_empty"),
    )


class Photo(HotelOwned, Base):
    """AI photo check (0015): one add-only row per uploaded photo. The file is PHOTO_DIR/<id>.jpg (db/photos.py)."""

    __tablename__ = "photos"

    task_id: Mapped[uuid.UUID | None]
    lost_item_id: Mapped[uuid.UUID | None]  # Lost & Found (0016): an item photo instead of a task photo
    repair_id: Mapped[uuid.UUID | None]  # Repairs (0022): the photo of a finished repair
    slot: Mapped[str]
    sha256: Mapped[str]

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "task_id"], ["tasks.hotel_id", "tasks.id"]),
        ForeignKeyConstraint(["hotel_id", "lost_item_id"], ["lost_items.hotel_id", "lost_items.id"]),
        ForeignKeyConstraint(["hotel_id", "repair_id"], ["repairs.hotel_id", "repairs.id"]),
        CheckConstraint(one_of("slot", ("bed", "bathroom", "mirror", "floor", "overview", "item", "repair")), name="slot"),
        CheckConstraint("num_nonnulls(task_id, lost_item_id, repair_id) = 1 AND (lost_item_id IS NULL) = (slot <> 'item') "
                        "AND (repair_id IS NULL) = (slot <> 'repair')", name="one_owner"),
    )


LOST_CATEGORY = ("electronics", "jewellery", "money", "documents", "clothing", "keys", "other")


class LostItem(HotelOwned, Base):
    """Lost & Found (0016): one row per found item. Never an ID image or a guest name (guest_ref = PMS reservation ref)."""

    __tablename__ = "lost_items"

    room_id: Mapped[uuid.UUID | None]
    place: Mapped[str | None]  # where found when not in a room
    description: Mapped[str]
    category: Mapped[str]
    valuable: Mapped[bool] = mapped_column(server_default=text("false"))
    storage_place: Mapped[str | None]
    hold_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # 30 days, valuable 90 (set by the app)
    status: Mapped[str] = mapped_column(server_default="held")
    guest_ref: Mapped[str | None]
    return_requested_by: Mapped[str | None]
    return_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    id_checked: Mapped[bool] = mapped_column(server_default=text("false"))  # seen, never stored
    return_approved_by: Mapped[str | None]
    return_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disposed_by: Mapped[str | None]
    disposed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        UniqueConstraint("hotel_id", "id"),  # target for same-hotel foreign keys
        CheckConstraint(one_of("status", ("held", "returned", "disposed")), name="status"),
        CheckConstraint(one_of("category", LOST_CATEGORY), name="category"),
        CheckConstraint("btrim(description) <> ''", name="description"),
        CheckConstraint("num_nonnulls(room_id, place) >= 1", name="where"),
        CheckConstraint("return_approved_by IS NULL OR (return_requested_by IS NOT NULL "
                        "AND return_approved_by <> return_requested_by)", name="two_people"),
        CheckConstraint("status <> 'returned' OR (id_checked AND return_approved_by IS NOT NULL AND returned_at IS NOT NULL)",
                        name="returned"),
        CheckConstraint("status <> 'disposed' OR (disposed_by IS NOT NULL AND disposed_at IS NOT NULL "
                        "AND disposed_at >= hold_until)", name="disposed"),
    )


class LossReport(HotelOwned, Base):
    """Lost & Found (0016): a guest's "I lost something". No guest name or phone (guest_ref = PMS reservation ref)."""

    __tablename__ = "loss_reports"

    description: Mapped[str]
    category: Mapped[str]
    room_id: Mapped[uuid.UUID | None]
    lost_on: Mapped[date | None]
    guest_ref: Mapped[str | None]
    status: Mapped[str] = mapped_column(server_default="open")
    lost_item_id: Mapped[uuid.UUID | None]

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        ForeignKeyConstraint(["hotel_id", "lost_item_id"], ["lost_items.hotel_id", "lost_items.id"]),
        CheckConstraint(one_of("status", ("open", "matched", "closed")), name="status"),
        CheckConstraint(one_of("category", LOST_CATEGORY), name="category"),
        CheckConstraint("btrim(description) <> ''", name="description"),
        CheckConstraint("status <> 'matched' OR lost_item_id IS NOT NULL", name="matched"),
    )


GUEST_AMENITIES = ("towels", "pillows", "blanket", "toiletries")  # "something broken" is a repair event, not a row


class GuestRequest(HotelOwned, Base):
    """Guest requests by QR code (0017): an amenity for a room, given to a cleaner. staff_id NULL = not given yet."""

    __tablename__ = "guest_requests"

    room_id: Mapped[uuid.UUID]
    item: Mapped[str]
    qty: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(server_default="open")
    staff_id: Mapped[uuid.UUID | None]
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        ForeignKeyConstraint(["hotel_id", "staff_id"], ["staff.hotel_id", "staff.id"]),
        CheckConstraint(one_of("item", GUEST_AMENITIES), name="item"),
        CheckConstraint("qty BETWEEN 1 AND 3", name="qty"),
        CheckConstraint(one_of("status", ("open", "done", "cancelled")), name="status"),
        CheckConstraint("(status = 'done') = (done_at IS NOT NULL)", name="done"),
        # One open request per room and item: the database stops double taps.
        Index("uq_guest_requests_one_open", "hotel_id", "room_id", "item", unique=True, postgresql_where=text("status = 'open'")),
        Index("ix_guest_requests_hotel_id_status", "hotel_id", "status"),
    )


class WebsiteRequest(HotelOwned, Base):
    """The hotel website (0021): a visitor books a room, or writes a message. The front desk answers and taps Done.
    0023: room_ids = the rooms picked for the booking (NULL = none was free), mail = did the email go out.
    0024: price, extras and last day to cancel as they were when booked; token_hash = the guest's private code, hashed.
    0025: found_hash = a second code, sent when the guest lost the first link; found_at = when.
    0028: checked_in_at = the front desk checked the guest in.
    0032: checked_out_at = the guest left the last of its rooms (POST /rooms/{id}/checkout).
    0029: topic = what a message is about (table or spa); none = a normal message.
    0030: booking_no = the number the guest sees (BK-1001), rates = price of one night per room type and of each extra when booked.
    A message sends two emails: mail says if both, one or none went out."""

    __tablename__ = "website_requests"

    kind: Mapped[str]
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(120))
    message: Mapped[str | None] = mapped_column(String(1000))
    topic: Mapped[str | None] = mapped_column(Text)
    room_type: Mapped[str | None]
    arrive: Mapped[date | None]
    leave: Mapped[date | None]
    rooms: Mapped[int | None] = mapped_column(Integer)
    adults: Mapped[int | None] = mapped_column(Integer)
    children: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(server_default="open")
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    room_ids: Mapped[list[uuid.UUID] | None] = mapped_column(ARRAY(Uuid))
    mail: Mapped[str | None] = mapped_column(Text)
    extras: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    total: Mapped[int | None] = mapped_column(Integer)
    currency: Mapped[str | None] = mapped_column(Text)
    cancel_until: Mapped[date | None]
    token_hash: Mapped[str | None] = mapped_column(Text)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    found_hash: Mapped[str | None] = mapped_column(Text)
    found_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    booking_no: Mapped[int | None] = mapped_column(Integer)
    rates: Mapped[dict | None] = mapped_column(JSONB)

    __table_args__ = (
        CheckConstraint("kind = 'room' OR num_nonnulls(booking_no, rates) = 0", name="number"),
        Index("uq_website_requests_booking_no", "hotel_id", "booking_no", unique=True),
        CheckConstraint("kind = 'room' OR num_nonnulls(found_hash, found_at) = 0", name="found"),
        CheckConstraint("checked_in_at IS NULL OR (room_ids IS NOT NULL AND cancelled_at IS NULL)", name="checked_in"),
        CheckConstraint("checked_out_at IS NULL OR checked_in_at IS NOT NULL", name="checked_out"),
        CheckConstraint("topic IS NULL OR (kind = 'message' AND topic IN ('table', 'spa'))", name="topic"),
        Index("uq_website_requests_found_hash", "found_hash", unique=True),
        CheckConstraint("extras <@ ARRAY['pickup', 'early_checkin']", name="extras"),
        CheckConstraint("total >= 0 AND (total IS NULL) = (currency IS NULL) AND (total IS NULL OR room_ids IS NOT NULL)", name="total"),
        CheckConstraint("kind = 'room' OR num_nonnulls(extras, total, currency, cancel_until, token_hash, cancelled_at) = 0", name="my_booking"),
        Index("uq_website_requests_token_hash", "token_hash", unique=True),
        CheckConstraint(one_of("kind", ("room", "message")), name="kind"),
        CheckConstraint("mail IN ('sent', 'failed') OR (kind = 'message' AND mail IN ('guest_only', 'hotel_only'))", name="mail"),
        CheckConstraint("kind = 'room' OR room_ids IS NULL", name="booking"),
        CheckConstraint(one_of("room_type", ("standard", "regular", "deluxe")), name="room_type"),
        CheckConstraint(one_of("status", ("open", "done")), name="status"),
        CheckConstraint("(status = 'done') = (done_at IS NOT NULL)", name="done"),
        CheckConstraint("CASE kind WHEN 'room' THEN message IS NULL AND num_nonnulls(arrive, leave, rooms, adults, children) = 5 "
                        "ELSE message IS NOT NULL AND num_nonnulls(room_type, arrive, leave, rooms, adults, children) = 0 END",
                        name="fields"),
        CheckConstraint("leave > arrive", name="dates"),
        CheckConstraint("rooms BETWEEN 1 AND 9 AND adults BETWEEN 1 AND 9 AND children BETWEEN 0 AND 9", name="counts"),
        Index("ix_website_requests_hotel_id_status", "hotel_id", "status"),
    )  # fmt: skip


# What can be broken in a room. A pick list and no free text, so no guest data is ever saved.
REPAIR_ITEMS = ("leak", "light", "smashed", "broken_furniture", "electrical", "bathroom_fixture", "window_or_door", "appliance",
                "stain_or_tear", "other")  # fmt: skip


class Repair(HotelOwned, Base):
    """Repairs (0020): one problem in a room, from the report to the supervisor's check. created_by = who reported it.
    No status column: new (no staff_id), assigned, fixing (started_at), fixed (fixed_at), checked (checked_at)."""

    __tablename__ = "repairs"

    room_id: Mapped[uuid.UUID]
    item: Mapped[str]
    blocks_room: Mapped[bool]
    details: Mapped[str | None]  # the guest's own words; staff reports have none
    guest_now: Mapped[bool] = mapped_column(server_default=text("false"))  # reported by the guest who is in the room now; false after checkout (0027)
    redo: Mapped[bool] = mapped_column(server_default=text("false"))  # sent back after the check: "not fixed"
    staff_id: Mapped[uuid.UUID | None]
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fixed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str | None]  # closed = the manager closed it, nobody's work is judged

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        ForeignKeyConstraint(["hotel_id", "staff_id"], ["staff.hotel_id", "staff.id"]),
        UniqueConstraint("hotel_id", "id"),  # target for same-hotel foreign keys
        CheckConstraint(one_of("item", REPAIR_ITEMS), name="item"),
        CheckConstraint(one_of("outcome", ("good", "not_fixed", "closed")), name="outcome"),
        CheckConstraint("char_length(details) BETWEEN 1 AND 300", name="details"),
        CheckConstraint("(outcome IS NULL) = (checked_at IS NULL)", name="checked"),
        CheckConstraint("checked_at IS NULL OR fixed_at IS NOT NULL", name="fixed_first"),
        CheckConstraint("started_at IS NULL OR staff_id IS NOT NULL", name="started_by"),
        # The database stops double reports: staff (no details) the same problem once per room, the guest in the room the same words once.
        Index("uq_repairs_one_open", "hotel_id", "room_id", "item", "blocks_room", unique=True,
              postgresql_where=text("fixed_at IS NULL AND details IS NULL AND NOT guest_now")),
        Index("uq_repairs_one_open_guest", "hotel_id", "room_id", text("lower(details)"), unique=True, postgresql_where=text("fixed_at IS NULL AND guest_now")),
        Index("ix_repairs_hotel_id_fixed_at", "hotel_id", "fixed_at"),
    )  # fmt: skip


MINIBAR_ITEMS = ("water", "soft_drink", "juice", "beer", "snack", "chocolate")


class MinibarUse(HotelOwned, Base):
    """Minibar use (0018): what the cleaner saw used at Finish. The front desk decides once: charged or waived."""

    __tablename__ = "minibar_uses"

    room_id: Mapped[uuid.UUID]
    task_id: Mapped[uuid.UUID]
    item: Mapped[str]
    qty: Mapped[int] = mapped_column(SmallInteger)
    cleaning_type: Mapped[str]
    outcome: Mapped[str | None]  # NULL = not decided yet
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None]

    __table_args__ = (
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"]),
        ForeignKeyConstraint(["hotel_id", "task_id"], ["tasks.hotel_id", "tasks.id"]),
        UniqueConstraint("hotel_id", "task_id", "item"),  # a rework Finish must not charge twice
        CheckConstraint(one_of("item", MINIBAR_ITEMS), name="item"),
        CheckConstraint("qty BETWEEN 1 AND 20", name="qty"),
        CheckConstraint(one_of("cleaning_type", ("stayover", "departure")), name="cleaning_type"),
        CheckConstraint(one_of("outcome", ("charged", "waived")), name="outcome"),
        CheckConstraint("(outcome IS NULL) = (decided_at IS NULL) AND (outcome IS NULL) = (decided_by IS NULL)", name="decided"),
        Index("ix_minibar_uses_open", "hotel_id", postgresql_where=text("outcome IS NULL")),
    )


class AiCall(HotelOwned, Base):
    """AI photo check (0015): one add-only row per AI call. Never the prompt or the answer text."""

    __tablename__ = "ai_calls"

    agent: Mapped[str]  # for example agent:#3
    model: Mapped[str]
    mode: Mapped[str]  # fake / live
    status: Mapped[str]  # ok / error
    tokens_in: Mapped[int | None]
    tokens_out: Mapped[int | None]
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    ms: Mapped[int]
    error: Mapped[str | None]  # a short code, never a message

    __table_args__ = (
        CheckConstraint(one_of("mode", ("fake", "live")), name="mode"),
        CheckConstraint(one_of("status", ("ok", "error")), name="status"),
    )


LINEN_TYPES_MODELS = ("sheets", "pillowcases", "bath_towels", "hand_towels", "washcloths", "bath_mats", "duvet_covers")
LAUNDRY_DIRECTIONS = ("dirty_collected", "washed", "restocked")


class Linen(HotelOwned, Base):
    """Linen stock per type per hotel (0019): par level and clean/dirty stock.
    Composite primary key (hotel_id, linen_type): no separate id PK.
    """

    __tablename__ = "linens"

    id: Mapped[uuid.UUID] = mapped_column(server_default=text("uuidv7()"))  # not PK: composite key below
    linen_type: Mapped[str]
    par_level_per_room: Mapped[int] = mapped_column(server_default="1")
    current_stock_clean: Mapped[int] = mapped_column(server_default="0")
    current_stock_dirty: Mapped[int] = mapped_column(server_default="0")

    __table_args__ = (
        CheckConstraint(one_of("linen_type", LINEN_TYPES_MODELS), name="linen_type"),
        CheckConstraint("par_level_per_room > 0", name="par_level"),
        CheckConstraint("current_stock_clean >= 0", name="clean_stock"),
        CheckConstraint("current_stock_dirty >= 0", name="dirty_stock"),
        PrimaryKeyConstraint("hotel_id", "linen_type", name="pk_linens"),
    )


class LaundryMovement(HotelOwned, Base):
    """One add-only row per linen stock change (0019)."""

    __tablename__ = "laundry_movements"

    linen_type: Mapped[str]
    qty: Mapped[int]
    direction: Mapped[str]
    room_id: Mapped[uuid.UUID | None]

    __table_args__ = (
        CheckConstraint(one_of("linen_type", LINEN_TYPES_MODELS), name="linen_type"),
        CheckConstraint("qty > 0", name="qty"),
        CheckConstraint(one_of("direction", LAUNDRY_DIRECTIONS), name="direction"),
        ForeignKeyConstraint(["hotel_id"], ["hotels.id"], name="fk_laundry_movements_hotel_id"),
        ForeignKeyConstraint(["hotel_id", "room_id"], ["rooms.hotel_id", "rooms.id"], name="fk_laundry_movements_hotel_id_room_id"),
        PrimaryKeyConstraint("id", name="pk_laundry_movements"),
    )
