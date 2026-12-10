"""P2-T07: log one finished agent run (DATA_MODEL §3.7). Simple POC: no model, tokens or cost (AI cost goes in ai_calls, P4-T01)."""

import json
from datetime import datetime

from sqlalchemy import Connection, text


def log_run(c: Connection, hotel_id, agent: str, event_id, status: str, output: dict,
            error_reason: str | None, started_at: datetime) -> bool:  # fmt: skip
    """Save the run inside the agent's own step, so the log and the change are saved together.

    The same agent on the same event twice is skipped quietly (returns False), like add_event.
    status: ok / needs_review / error. output: IDs and numbers only, never guest data.
    error_reason: a short code such as the error type name, never an error message (it may hold guest data).
    finished_at is the real time of saving (clock_timestamp, not now() = start of the step).
    """
    row = c.execute(
        text("INSERT INTO agent_runs (hotel_id, agent_name, input_event_id, status, output, error_reason, "
             "started_at, finished_at, created_by, updated_by) "
             "VALUES (:h, :a, :e, :s, CAST(:o AS jsonb), :r, :t, clock_timestamp(), :a, :a) "
             "ON CONFLICT (hotel_id, agent_name, input_event_id) DO NOTHING RETURNING id"),
        {"h": hotel_id, "a": agent, "e": event_id, "s": status, "o": json.dumps(output), "r": error_reason,
         "t": started_at},
    )  # fmt: skip
    return row.scalar() is not None
