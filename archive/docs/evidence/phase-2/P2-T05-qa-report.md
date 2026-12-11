# P2-T05 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (database, migration, worker) · Decision: D-023 (X1 = A)

## A. Task summary

Job queue and worker, built as a **simple POC** (owner chose "a+go": Postgres, no library):

1. `jobs` table: hotel_id, kind, payload (IDs only), status `pending` / `done` / `failed`; forced hotel wall.
2. `add_job()` adds a job in the caller's own database step, so an undone change never leaves a job.
3. `next_job()` (SECURITY DEFINER, `FOR UPDATE SKIP LOCKED`) gives the oldest pending job; two workers never take the same job.
4. `run_one()`: success = done; error or unknown kind = failed, and the handler's changes are undone (savepoint).
5. Worker loop: one job at a time, waits 1 second when idle. No handlers yet.

Not built (D-023): retries, attempts count, timers, priorities, LISTEN/NOTIFY, `running` status, dashboard, outbox sender, Redis.

## B. File change table

| File | Change |
|---|---|
| db/models.py | added `Job` model |
| db/jobs.py | new: `add_job()`, `run_one()` |
| db/migrations/versions/0005_jobs.py | new: table, checks, index, column-limited grants (no DELETE), forced hotel wall, `next_job()` |
| worker/__main__.py | stub replaced by the job loop (plan item 5, approved) |
| docker-compose.yml | worker gets hk_app login settings, waits for `migrate`, `restart: unless-stopped`; comment "no queue container" |
| tests/test_jobs.py | new: 12 tests (written first, failed first) |
| tests/test_rls.py, tests/test_migrations.py | `jobs` added to the table lists (+ one fake row per hotel) |
| docs/DECISIONS.md | D-023 |
| docs/TECH_STACK.md, docs/ARCHITECTURE.md, docs/DATA_MODEL.md | queue = Postgres (D-023); X1 closed |
| docs/research/P2-T05-job-queue.md | plan (approved) |
| docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md | tracking |

## C. Functionality protection

Only the empty worker stub was replaced, as the approved plan says. No endpoint, table, login or test was removed. The worker now starts after the `migrate` step instead of right after `db`, so the jobs table exists first.

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS |
| 2 | Regression | qa-verifier | PASS (65 before → 76, then 77 after the QA fixes; 0 failed) |
| 3 | Security | security-reviewer | GO, no blockers (notes in F) |
| 4 | Exploratory | senior-qa-tester | GO, with one bug (BUG-1: worker not restarted) → fixed |
| 5 | Database | database-reviewer | PASS (no model/migration drift; up/down/up OK; lock stays in the caller's step) |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | GO with 2 doc fixes → fixed |
| 8 | Integration | qa-verifier | PASS for the database; **BLOCKED** for Docker (owner's stack is running, not rebuilt) |
| — | Errors | error-investigator | Not needed (no failures) |

**Fixed after QA:**
1. App may INSERT only hotel_id, kind, payload, created_by, updated_by (so it cannot add a job already `done` or with an old date). +1 test case.
2. Worker: `restart: unless-stopped` in docker-compose.yml (BUG-1: one database drop stopped the worker for good).
3. TECH_STACK.md row "Procrastinate or PgQueuer — to decide" → "Not chosen (D-023)".
4. PROGRESS.md row updated.

**Second QA round (after approval, 2026-12-10):** qa-verifier PASS (77 passed), database PASS (0 drift; 4 minor notes), security PASS (4 minor notes), lead pass with doc fixes, senior-qa-tester GO with one MAJOR. Fixed, tests first (both failed first):
5. **MAJOR — one buggy handler could freeze the queue for every hotel.** If a handler hid a database error, the undo point was never undone, so marking the job failed also broke and the job stayed `pending` forever. `run_one` now uses plain `SAVEPOINT` / `RELEASE` / `ROLLBACK TO SAVEPOINT`, so the job ends as `failed`. Test: `test_handler_that_hides_a_db_error_is_failed_and_does_not_block_the_queue`.
6. A handler that switched hotel left its job `pending` (re-run forever). `run_one` sets the job's hotel again before marking it. Test: `test_handler_that_switches_hotel_still_gets_its_job_marked`.
7. Stale "X1 open" lines fixed in DATA_MODEL, API_SPEC, AGENT_CONTRACTS, RESEARCH_SUMMARY, TRACEABILITY, TEST_PLAN and the research doc header.

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make check"` (after fixes) | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE; docker build: SKIPPED) |
| `sg docker -c "uv run pytest -q"` (after fixes) | 77 passed, 0 failed, 0 skipped |
| Re-check after the second QA round, 2026-12-10 (shared tree, also holds the other session's P2-T06/T07 work) | `make check` ALL RUN CHECKS PASSED; `pytest -q` 87 passed, 0 failed, 0 skipped; `tests/test_jobs.py` 14 passed (the 2 new tests were already in commit 26bdda0) |
| migration up → down 0004 → up (qa-verifier, throwaway db) | table, policy and `next_job()` gone at 0004, back at head |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |

## F. Security findings

- Hotel wall forced on `jobs`. A hotel cannot read, add or change another hotel's job (tested).
- App cannot DELETE a job or change its kind or payload (tested); now also cannot set status, id or dates when adding (tested).
- Logs keep only job id, kind and the error class name. No payload, no guest data.
- Note: any hk_app session (also the API) may call `next_job()`. It shows one job id + hotel id of any hotel and locks that job. Same pattern as `hotel_of_user` (0002). Fix later: a separate worker login.
- Note: payload "IDs only" is a comment rule, not checked in code.
- Note: `next_job()` works because the table owner skips the wall (superuser), like 0002. It fails safe (finds nothing) otherwise.

## G. Regression

Full suite before: 65 passed. After: 77 passed (12 new). No old test lost or changed in meaning.

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `git diff --check` clean. `docs/agentic/`, `docs/research/P2-T06-idempotency.md` and `docs/research/P2-T07-agent-runs.md` are not from this task and were not touched.

## I. Outstanding items (none block)

1. `make up` with the new worker settings not yet run (the owner's app is running; a rebuild restarts it). Check: `make up`, then the worker log shows `worker_started`.
2. A job that keeps crashing the worker is picked again forever (no attempts count) — D-023 risk kept.
3. ~~A handler that switches hotel leaves its job pending~~ — fixed in the second round (item 5–6 in D). Handlers that call `commit()` or `rollback()` themselves are still not guarded: rule for handlers, never do that.
4. No status index and no clean-up of finished jobs (`ponytail:` comment in 0005).
5. Each agent must ship its handler in the same change as its first `add_job`, or its jobs end as `failed`.
6. Not in repo tests: worker crash mid-job leaves the job pending (reviewers checked by reading the code).
7. Separate worker login for `next_job()`; payload-IDs-only check in code.
8. pr-review-toolkit is not installed; lead-reviewer used its manual checklist.

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** one jobs table, two helpers, one database function, a worker loop, 12 tests.
- **WHY:** agents can hand work to the background safely: once, in the right hotel, never lost when a change is undone.
- **HOW:** plain Postgres with `FOR UPDATE SKIP LOCKED`; no new library, no new container.
- **FILES:** see B.
- **TESTING:** see E.
- **RESULT:** all five plan items work and are tested; nothing extra was built.
