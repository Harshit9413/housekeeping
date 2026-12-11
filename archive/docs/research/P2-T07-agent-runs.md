# P2-T07 — agent_runs log table: plan (simple POC)

Date: 2026-12-10 · Risk: Major (database, migration) · Status: approved by owner 2026-12-10; built

Sources: docs/DATA_MODEL.md §1 rule 3 (append-only) and §3.7 (agent_runs), D-006 X7 (our own tables, no OpenTelemetry),
docs/TRACEABILITY.md rows 29 and 88, CLAUDE.md safety rule 4 (everything traceable).
No web research needed: same pattern as migrations 0004 and 0005.

## What gets built

1. **Table `agent_runs`** (migration 0006), one row per finished agent run:
   - `agent_name` (for example `agent:#4`), `input_event_id` (links to `events_outbox`)
   - `status`: `ok` / `needs_review` / `error` (fixed list)
   - `output` (JSON, IDs and numbers only, never guest data), `error_reason` (text, empty when ok)
   - `started_at`, `finished_at`
   - UNIQUE(hotel_id, agent_name, input_event_id): the same agent never runs twice on the same event.
   - Hotel wall (forced), as in 0002/0004/0005. Append-only: the app may only read and add rows (no UPDATE, no DELETE).
2. **`db/agent_runs.py` `log_run(c, hotel_id, agent, event_id, status, output, error_reason, started_at)`**,
   called inside the agent's own step, so the log and the change are saved together. A second run on the same event
   is skipped quietly (returns False), like `add_event`.

## Not built (add later)

- `model`, `tokens`, `cost`, `input_hash`, `error_code`: agents #2, #1 and #4 use no AI. AI cost goes in `ai_calls` (P4-T01).
- Masking code: the output holds IDs and numbers only, so there is nothing to mask yet.
- Calling `log_run` from agents: each agent task (P2-T11…T13) does that.

## Tests first (tests/test_agent_runs.py)

- A run is saved with its status and output.
- The same agent on the same event twice → one row (second returns False).
- Two different agents on the same event → two rows.
- Status other than ok / needs_review / error is refused.
- The app cannot UPDATE or DELETE a run.
- Hotel A cannot see or add hotel B's runs.
- `agent_runs` added to the table lists in tests/test_rls.py and tests/test_migrations.py.

## Files

New: db/migrations/versions/0006_agent_runs.py, db/agent_runs.py, tests/test_agent_runs.py.
Changed: db/models.py (AgentRun model), DATA_MODEL §3.7 note, test table lists, tracking docs.
