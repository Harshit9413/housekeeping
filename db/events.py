"""P2-T04: save an event in the outbox (docs/EVENTS.md §1). Simple POC, five features only (D-022)."""

import json

from sqlalchemy import Connection, text


def add_event(c: Connection, hotel_id, name: str, key: str, payload: dict, by: str) -> bool:
    """Add the event inside the caller's own transaction, so it is saved only if the change is saved.

    The same key twice in one hotel is skipped quietly (returns False), so the change is not undone.
    payload: IDs only, never a guest name or other personal data.
    """
    row = c.execute(
        text("INSERT INTO events_outbox (hotel_id, event_name, idempotency_key, payload, created_by, updated_by) "
             "VALUES (:h, :n, :k, CAST(:p AS jsonb), :by, :by) "
             "ON CONFLICT (hotel_id, idempotency_key) DO NOTHING RETURNING id"),
        {"h": hotel_id, "n": name, "k": key, "p": json.dumps(payload), "by": by},
    )  # fmt: skip
    return row.first() is not None
