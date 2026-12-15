"""AI photo check: where photos live and which photos belong to the current cleaning round.

A photo row is add-only; the file is PHOTO_DIR/<row id>.jpg. A round starts at the task's newest Start
(a failed room goes back to the same task, so a Fail starts a new round with new photos).
"""

import os
from pathlib import Path

from sqlalchemy import Connection, text

SLOTS = ("bed", "bathroom", "mirror", "floor", "overview")

# The task's photos since its newest cleaning_started (params :h, :t as text).
ROUND = ("p.hotel_id = :h AND p.task_id = CAST(CAST(:t AS text) AS uuid) "
         "AND p.created_at >= (SELECT max(e.created_at) FROM events_outbox e WHERE e.hotel_id = :h "
         "AND e.event_name = 'cleaning_started' AND e.payload->>'task_id' = CAST(:t AS text))")
# Newest photo per slot in this round.
CURRENT = f"SELECT DISTINCT ON (p.slot) p.slot, p.id FROM photos p WHERE {ROUND} ORDER BY p.slot, p.created_at DESC, p.id DESC"


def current_photos(c: Connection, hotel_id, task_id) -> dict[str, str]:
    """slot -> photo id (as text) for this round. A slot with no photo is missing from the dict."""
    rows = c.execute(text(CURRENT), {"h": hotel_id, "t": str(task_id)})
    return {r.slot: str(r.id) for r in rows}


def photo_path(photo_id) -> Path:
    """Read HK_PHOTO_DIR on every call, so tests can point it at a temp folder."""
    return Path(os.environ.get("HK_PHOTO_DIR", "/data/photos")) / f"{photo_id}.jpg"
