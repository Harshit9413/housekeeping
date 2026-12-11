# P2-T07 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (database, migration) · Plan: docs/research/P2-T07-agent-runs.md (approved by owner 2026-12-10)

## A. Task summary

`agent_runs` log table (X7), built as a **simple POC**:

1. Table: hotel, agent name, input event, status `ok` / `needs_review` / `error`, output (IDs and numbers only), error reason (short code), started and finished times.
2. `log_run()` adds one row. The same agent on the same event is logged once (later tries are skipped).
3. A run can only point at an event of its own hotel (same-hotel foreign key).
4. The app can only read and add rows: no change, no delete. Forced hotel wall.

Not built (DATA_MODEL §3.7 note): input_hash, error_code, model, tokens, cost (these come in `ai_calls`, P4-T01).

## B. File change table

| File | Change |
|---|---|
| db/migrations/versions/0006_agent_runs.py | new: UNIQUE(hotel_id, id) on events_outbox; agent_runs table, checks, same-hotel FK, unique run rule, index, SELECT + INSERT grant only, forced hotel wall |
| db/models.py | `AgentRun` model; UNIQUE(hotel_id, id) on `EventOutbox` |
| db/agent_runs.py | new: `log_run()` |
| tests/test_agent_runs.py | new: 7 tests |
| tests/test_rls.py, tests/test_migrations.py | `agent_runs` added to the table lists |
| docs/DATA_MODEL.md, docs/AGENT_CONTRACTS.md, docs/TRACEABILITY.md | "built as POC" notes, file names |
| docs/ISSUES.md | ISS-025, ISS-026 (fixed), ISS-027 (open notes for P2-T10) |

## C. Functionality protection

Nothing removed. One addition to an old table: a UNIQUE(hotel_id, id) on events_outbox. `id` is already unique, so no row can break it. It is needed so the database itself can check that a run points at an event of the *same* hotel. The lead reviewer judged it justified.

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS (all 7 agent_runs tests pass) |
| 2 | Regression | qa-verifier | PASS (87 passed, 0 failed) |
| 3 | Security | security-reviewer | PASS (minor notes in F) |
| 4 | Exploratory | senior-qa-tester | NO-GO until MAJOR-1 fixed → fixed → GO |
| 5 | Database | database-reviewer | FAIL (constraint name) → fixed |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | pass with fixes → fixed |
| 8 | Integration | qa-verifier | PASS: up → down 0005 → up → base → up; **0 model drift** (alembic compare_metadata) |
| — | Errors | error-investigator | not needed (cause clear) |

**Fixed after QA (tests first where code changed):**
1. **MAJOR-1 / ISS-025:** finished_at used `now()` (start of the database step), so a run could look like it finished before it started. `log_run` now saves `clock_timestamp()` (the real time). New test: `test_finished_is_not_before_started_when_timed_inside_the_step`.
2. **ISS-026:** the new unique rule had a different name in the migration and in the model. Migration now uses `uq_events_outbox_hotel_id_id`.

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make check"` | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE; build: SKIPPED) |
| `sg docker -c "uv run pytest -q"` | 87 passed, 0 failed, 0 skipped |
| migrations up/down/up (qa-verifier, throwaway db) | 10 tables at head, 9 at 0005, 0 at base, 10 again |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |

## F. Security findings

- Forced hotel wall on agent_runs; another hotel's rows are hidden and cannot be added (tested).
- App cannot UPDATE or DELETE a run (tested) — the log cannot be rewritten (safety rule 4).
- A run cannot point at another hotel's event (same-hotel FK).
- Note: error_reason is free text. Rule in the code comment: a short code (error type name), never a message. Checked in code later (ISS-027).
- Note: output "IDs and numbers only" is a comment rule, not checked in code.

## G. Regression

Before (commit 26bdda0): 78 passed, 1 failed (P2-T05 queue-freeze test; fix not committed yet). After: 87 passed, 0 failed (+7 agent_runs tests, +1 event test; the failing test now passes).

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `git diff --check` clean. `docs/agentic/` and `docs/research/P2-T08-room-states.md` are other work, not touched.

**Local database:** if migration 0006 already ran on your local database before the ISS-026 fix, run downgrade to 0005 and upgrade again (fake data only).

## I. Outstanding items (none block) — ISS-027, for P2-T10

1. An `error` run logged inside a job step that then fails is undone with it. The Orchestrator should log errors in its own step.
2. After an `error` row, a later good retry is skipped by the unique rule.
3. A handler that commits or releases the job savepoint makes its job stay pending.
4. Weak checks: output may be null or a list; error_reason may be set when ok.
5. Small extras not removed (POC): index `ix_agent_runs_hotel_id` is covered by the unique rule; INSERT grant is on all columns.

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** one table, one helper, one migration, 7 tests.
- **WHY:** every agent run is written down — who, which event, result, when (safety rule 4).
- **HOW:** plain Postgres rules: unique run per agent and event, same-hotel FK, add-only grant, hotel wall.
- **RESULT:** plan items 1–4 work and are tested; nothing extra was built.
