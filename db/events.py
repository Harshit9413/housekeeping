"""P2-T04: save an event in the outbox (docs/EVENTS.md §1). Simple POC, five features only (D-022).
P2-T06: a new event also adds one `event.route` job in the same step; a duplicate adds none.
"""

import json
import uuid

from sqlalchemy import Connection, text

from db.jobs import add_job


def add_event(c: Connection, hotel_id, name: str, key: str, payload: dict, by: str) -> bool:
    """Add the event inside the caller's own transaction, so it is saved only if the change is saved.

    The same key twice in one hotel is skipped quietly (returns False), so the change is not undone.
    A new event also gets one `event.route` job (handler: Orchestrator, P2-T10), so it is routed once.
    payload: IDs only, never a guest name or other personal data.
    A room_id is saved in one text form (P2-T13 QA F-1: agent #4 matches it as text); a bad one is refused.
    """
    if "room_id" in payload:
        payload = payload | {"room_id": str(uuid.UUID(str(payload["room_id"])))}
    row = c.execute(
        text("INSERT INTO events_outbox (hotel_id, event_name, idempotency_key, payload, created_by, updated_by) "
             "VALUES (:h, :n, :k, CAST(:p AS jsonb), :by, :by) "
             "ON CONFLICT (hotel_id, idempotency_key) DO NOTHING RETURNING id"),
        {"h": hotel_id, "n": name, "k": key, "p": json.dumps(payload), "by": by},
    )  # fmt: skip
    event_id = row.scalar()
    if event_id is None:
        return False
    add_job(c, hotel_id, "event.route", {"event_id": str(event_id)}, by)
    return True
