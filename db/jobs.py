"""P2-T05: a simple job queue in Postgres, no library (D-023).

A job is added in the same step as the change that needs it, so an undone change never leaves a job.
No retries, no timers, no priorities: add them when a real agent needs them.
"""

import json

import structlog
from sqlalchemy import Connection, text

from db import engine, set_hotel


def add_job(c: Connection, hotel_id, kind: str, payload: dict, by: str) -> None:
    """Add a job inside the caller's step. Payload holds IDs only, never guest data."""
    c.execute(
        text("INSERT INTO jobs (hotel_id, kind, payload, created_by, updated_by) "
             "VALUES (:h, :k, CAST(:p AS jsonb), :by, :by)"),
        {"h": hotel_id, "k": kind, "p": json.dumps(payload), "by": by},
    )  # fmt: skip


def run_one(handlers: dict, kinds: list[str] | None = None) -> bool:
    """Run the oldest pending job of any hotel (only of these kinds, if given). False when nothing is pending.

    handlers maps a job kind to fn(c, hotel_id, payload). The handler runs inside the job's hotel wall.
    Success = done. Error or unknown kind = failed, and the handler's changes are undone.
    If the worker dies mid-job, the whole step rolls back and the job stays pending.
    """
    with engine().begin() as c:
        row = c.execute(text("SELECT id, hotel_id FROM next_job(:k)"), {"k": kinds}).first()
        if row is None:
            return False
        job_id, hotel_id = row
        set_hotel(c, hotel_id)
        kind, payload = c.execute(text("SELECT kind, payload FROM jobs WHERE id = :id"), {"id": job_id}).one()
        status = "failed"
        if kind in handlers:
            c.execute(text("SAVEPOINT job"))  # undo point: only the handler's changes are undone on error
            try:
                handlers[kind](c, hotel_id, payload)
                c.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))  # run commit-time checks (room history) inside the undo point
                c.execute(text("RELEASE SAVEPOINT job"))  # fails if the handler hid a DB error
                status = "done"
            except Exception as e:
                c.execute(text("ROLLBACK TO SAVEPOINT job"))  # clears that error too, so the queue is not blocked
                structlog.get_logger().warning("job_failed", job_id=str(job_id), kind=kind, error=type(e).__name__)
        else:
            structlog.get_logger().warning("job_failed", job_id=str(job_id), kind=kind, error="unknown kind")
        set_hotel(c, hotel_id)  # a handler may have switched hotel; the job must still be marked
        c.execute(
            text("UPDATE jobs SET status = :s, updated_at = now(), updated_by = 'worker' WHERE id = :id"),
            {"s": status, "id": job_id},
        )
        return True
