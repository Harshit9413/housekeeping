# P2-T06 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (events, queue) · Plan: docs/research/P2-T06-idempotency.md (approved by owner 2026-12-10)

## A. Task summary

Same event twice is ignored, built as a **simple POC**:

1. `add_event()` already skipped a duplicate key (P2-T04, `ON CONFLICT DO NOTHING`).
2. New: a *new* event also adds one `event.route` job in the same database step (D-023 queue). A duplicate adds no job.
3. So the Orchestrator (P2-T10) handles each event once.

Not built: catch-up poll (removed with 2.1, D-020), webhook endpoint (no PMS link yet, PI-29), the `event.route` handler (P2-T10).

## B. File change table

| File | Change |
|---|---|
| db/events.py | `add_event()` adds one `event.route` job for a new event; returns False for a duplicate (no job) |
| tests/test_events_outbox.py | new `test_webhook_same_event_once`; the "undone step" test now also checks no job is left |
| docs/TEST_PLAN.md, docs/TRACEABILITY.md | test and file names filled in |
| docs/research/P2-T06-idempotency.md | plan; header says approved and built |
| tracking | PROGRESS, phase-2.md, WORK_DIARY, session log |

## C. Functionality protection

`add_event()` keeps its signature and its True / False answer. No table, endpoint or login changed. One test was removed during QA: `test_undone_step_leaves_no_event_and_no_job`, which repeated the older test that now checks jobs = 0. No check was lost. A second, duplicate definition of `test_webhook_same_event_once` (Python ran only one of them) was also removed.

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS |
| 2 | Regression | qa-verifier | PASS (87 passed, 0 failed) |
| 3 | Security | security-reviewer | PASS (minor notes in F) |
| 4 | Exploratory | senior-qa-tester | GO |
| 5 | Database | database-reviewer | see P2-T07 report (shared review) |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | pass with fixes → fixed |
| 8 | Integration | qa-verifier | PASS (migrations up/down/up; 0 model drift) |
| — | Errors | error-investigator | not needed |

**Fixed after QA:** the duplicate test definition and the repeated test (both removed, see C); an extra blank line at the end of tests/test_events_outbox.py (`git diff --check`).

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make check"` | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE; build: SKIPPED) |
| `sg docker -c "uv run pytest -q"` | 87 passed, 0 failed, 0 skipped |
| `test_webhook_same_event_once` | passes: same event twice → 1 event, 1 job, handler runs once |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean (after the blank-line fix) |

## F. Security findings

- The job payload holds only the event id. No guest data.
- The job is added inside the caller's hotel step, so the hotel wall applies (tested in tests/test_jobs.py).
- Note: until P2-T10 adds the `event.route` handler, these jobs end as `failed` when a worker runs (P2-T05 report I.5).

## G. Regression

Before (commit 26bdda0): 78 passed, 1 failed. The failing test was the P2-T05 queue-freeze test; its fix (plain SAVEPOINT in db/jobs.py) is in the tree but not committed yet. After: 87 passed, 0 failed.

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `docs/agentic/` and `docs/research/P2-T08-room-states.md` belong to other work and were not touched.

## I. Outstanding items (none block)

1. `event.route` handler comes in P2-T10 (Orchestrator).
2. Webhook endpoint waits for the PMS link (PI-29). The test keeps the TEST_PLAN name.

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** 4 lines in `add_event()`, 1 test.
- **WHY:** the same event never starts the same work twice.
- **HOW:** reuse the existing duplicate check; add the job only when a new event row was saved.
- **RESULT:** the sub-phase 2.2 exit test passes; nothing extra was built.
