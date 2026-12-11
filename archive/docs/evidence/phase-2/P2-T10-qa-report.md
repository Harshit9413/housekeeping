# P2-T10 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (database, migration, job queue) · Plan: docs/research/P2-T10-T13-orchestrator-agents.md + D-025 (owner: "Approved. The D-025 document changes and simplified POC scope are approved", then "go P2-T10")

## A. Task summary

The Orchestrator (fixed code flow, no AI), built as a **simple POC**:

1. One `event.route` job = one event. `worker/orchestrator.py` looks the event up in a fixed table (`ROUTES`) and changes the room with `change_room()` (so a history row is always written).
2. Four routes: `pms.checkout` → vacant + dirty; `cleaning_done` → clean; `inspection_passed` → inspected; `inspection_failed` → dirty (rework, D-025).
3. **No event ever clears Out of order / Out of service** (D-025 said checkout; we apply it to all 4 events, which is stricter). A checkout still makes the room vacant.
4. After the room change, the route's agents run in order and each run is logged in agent_runs. The agent lists are empty now; P2-T11 to P2-T13 fill them.
5. Migration 0009: new `tasks` table (hotel wall), **Ready guard** (only agent #4 may set a task to ready) and **room guard** (a room state change without a history row is refused, closes ISS-028).

Not built: agents #2, #1, #4 (P2-T11..T13); board_state (PI-01); API or screens.

## B. File change table

| File | Change |
|---|---|
| worker/orchestrator.py | new: `BLOCKED`, `ROUTES`, `route()` |
| worker/\_\_main\_\_.py | worker handlers now `{"event.route": orchestrator.route}` |
| db/migrations/versions/0009_tasks_and_guards.py | new: tasks table + grants + forced hotel wall; Ready guard trigger; room history guard (deferred, only on the 8 state columns); downgrade |
| db/models.py | `Task` model (0 drift with the migration) |
| db/jobs.py | 1 line: run commit-time checks inside the job's undo point (QA fix) |
| tests/test_orchestrator.py | new: 20 tests |
| tests/test_rls.py, tests/test_migrations.py | tasks in the table lists; hotel A cannot add a task for hotel B |
| docs/DATA_MODEL.md, docs/ISSUES.md | "built in P2-T10" note; ISS-028 fixed; ISS-027, ISS-031 notes; new ISS-032 |

## C. Functionality protection

Nothing removed or renamed. Migrations 0001–0008 not changed. `db/jobs.py` got one added line; all 14 job tests still pass. All old tests pass.

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS: each event gives the right room state + one history row with the event id |
| 2 | Regression | qa-verifier | PASS: 139 at 3e612ac → 150 (first build) → **159 after fixes**, 0 old tests removed |
| 3 | Security | security-reviewer | Cleared with 1 fix (queue freeze, fixed below). Holds: other-hotel events fail; hk_app cannot disable triggers, delete tasks or set session_replication_role; no SQL injection; no guest data in logs |
| 4 | Exploratory / API | senior-qa-tester | GO. Reproduced the queue freeze (fixed). Bad input all handled safely. API: N/A (no endpoint) |
| 5 | Database | database-reviewer | PASS, 2 medium findings (both fixed), 2 low notes (ISS-032); compare_metadata 0 differences |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | Pass with fixes → fixed; lint, format, typecheck NOT AVAILABLE |
| 8 | Integration | qa-verifier | PASS: one head `0009`; up / down / up covered |
| — | Performance | — | N/A (one event = 2 small reads + 1 update) |
| — | Errors | error-investigator | N/A (every failure was a planned red test) |

**Fixed after QA (tests first: 4 red → all green):**
1. **Queue freeze (security, senior-qa; medium).** A job that changed a room without history passed its own step, then failed at commit. So the job stayed `pending` and was picked again forever. Fix: `SET CONSTRAINTS ALL IMMEDIATE` in `run_one` (the room check now runs inside the job's undo point, so the job ends as `failed`). Test: `test_bad_job_does_not_block_the_queue`.
2. **Ready guard too wide (database, security; medium).** Once a task was ready, no other agent could edit it at all (for example its priority). Fix: the guard checks only a change **to** ready. Test: added to `test_only_agent_4_can_set_ready`.
3. **Room guard too wide (database; medium).** Changing a room's floor or number needed a history row. Fix: the guard watches only the 8 state columns. Test: added to `test_room_change_without_history_is_refused`.
4. **Blocked room on all events (lead).** Test now covers all 4 events × Out of order and Out of service (8 cases).
5. **Other hotel (lead nit, senior).** Both orchestrator reads now also filter by hotel. Test: `test_event_for_another_hotels_room_changes_nothing`.
6. **Agent #4 last (security, lead).** Comment in `ROUTES`: #4 must be the last agent in a route, because its "I am #4" mark lasts until the job step ends.

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make check"` | ALL RUN CHECKS PASSED (lint, format, typecheck NOT AVAILABLE; build skipped) |
| pytest inside `make check` | **159 passed**, 0 failed, 0 skipped |
| `sg docker -c "uv run pytest -q tests/test_orchestrator.py"` | 20 passed (red run before the fixes: 4 failed, 16 passed) |
| migrations 0009 → 0008 → 0009 (qa-verifier) | PASS |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |

## F. Security findings

- Hotel wall on `tasks` (forced); hotel A cannot add a task for hotel B (tested). An event naming another hotel's room fails, and that room is not changed (tested).
- Safety rule 3: a task can be set to ready only when the job says it is agent #4 (database trigger, tested both ways).
- Safety rule 4: every room state change must have a history row in the same step, or the database refuses it (tested).
- Safety rule 1: routing is a fixed table, no AI.
- **Known limit (ISS-031):** any code with the app login could claim to be agent #4. This stops mistakes, not attacks. Later fix: a separate database login for agent #4.
- **Known limit (ISS-028 note):** if code changes a room with `change_room()` and then with a plain UPDATE in the same step, the second change is not caught (a history row from the same moment already exists).

## G. Regression

Before (commit 3e612ac): 139 passed. After: 159 passed (+20 orchestrator tests; hotel-wall and migration tests now also cover `tasks`). No old test removed or weakened.

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `git diff --check` clean. Not touched: `docs/agentic/` (another session's work).

## I. Outstanding items (none block)

- ISS-027 (POC choice): if an agent fails, the whole step is undone, so no agent_runs row is left for that failure; the job shows `failed` and the worker log has the error type.
- ISS-031: notes for P2-T13 (agent #4 runs last; the "I am #4" mark can be claimed by any app code).
- ISS-032 (new, low): no index on room history (room_id, created_at); nothing stops two open tasks for one room (DM-P2); the orchestrator does not check the room's earlier state (for example "inspection passed" on a dirty room); research §1 says `checkout`, the code says `pms.checkout` — the demo button must send `pms.checkout`.
- The security-guidance plugin is not installed (owner may run `/plugin install security-guidance`).

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** a fixed event → room-change table, a tasks table, two database guards, a 1-line queue fix, 20 tests.
- **WHY:** rooms change only through traceable steps (rule 4); only agent #4 can ever make a task ready (rule 3); one bad job cannot stop the queue.
- **HOW:** plain Python table + Postgres triggers; no new dependency.
- **RESULT:** all 4 demo events work and are tested; nothing extra built.

---

# Fix round after commit 97cca47 (migration 0010)

Owner: "commit first, then fix 2 and 3". P2-T10 was committed as **97cca47** (15 files, not pushed). Items 1 (separate database login for agent #4) and 4 (earlier-state check) were **not** done, as asked.

## A. Summary
1. **Fix 2 (ISS-028 gap):** the room guard now also needs each room change to add exactly 1 to `version`. A plain UPDATE after `change_room()` in the same step is refused. Ponytail limit: a plain UPDATE that also adds 1 to `version` still gets through (stops mistakes, not attacks).
2. **Fix 3 (ISS-032 item 2, DM-P2):** one open task per room. A partial unique index (a database rule that covers only some rows) on `tasks (hotel_id, room_id) WHERE status <> 'ready'`. Built per room, not "per day" (the POC table has no date column). Owner: "per room is fine".

## B. Files
| File | Change |
|---|---|
| db/migrations/versions/0010_tighter_guards.py | new: version rule in `rooms_need_history()`, index `uq_tasks_one_open_per_room`; downgrade puts 0009 back |
| db/models.py | `Task`: the same index (0 drift) |
| tests/test_orchestrator.py | 2 new tests: `test_plain_update_after_change_room_is_refused`, `test_one_open_task_per_room` |
| docs | ISSUES (ISS-028, ISS-032), DATA_MODEL (tasks note, DM-P2), PROGRESS, phase-2, session log, WORK_DIARY |

## C. Protection
Nothing removed. 0009 not changed (a new migration instead). The trigger is kept; only the function body changes.

## D. QA Army
| Team | Agent | Result |
|---|---|---|
| 1 Functional, 2 Regression, 8 Integration | qa-verifier | PASS: 159 → 161; up / down / up to 0009 and to base; drift 0 |
| 3 Security | security-reviewer | PASS: hotel wall holds, the index leaks nothing about other hotels, no new grants, no guest data in errors |
| 4 Exploratory / 6 Performance | senior-qa-tester | GO: 12 extra cases pass; both new tests fail on 0009 (real guards). API: N/A |
| 5 Database | database-reviewer | PASS: 7 probes, drift 0, NULL-safe, downgrade loses no data |
| 7 Code quality | lead-reviewer | PASS with fixes: docs (done); DM-P2 written down (done; owner confirmed "per room") |
| UI, Errors | — | N/A (no screens; every failure was a planned red test) |

**Applied after QA:** a `not_ready` task still counts as open (test step added; lead, senior); clearer error text "(or version not +1)" (database, senior).

## E. Tests
| Command | Result |
|---|---|
| red run of the 2 new tests | both failed "DID NOT RAISE" (expected) |
| `sg docker -c "uv run pytest -q tests/test_orchestrator.py"` | 22 passed |
| `sg docker -c "make check"` | ALL RUN CHECKS PASSED; **161 passed** (lint, format, typecheck NOT AVAILABLE) |

## F. Security
Hotel wall unchanged; the unique key starts with `hotel_id`, so hotels cannot block or probe each other (tested by security and senior QA).

## G. Regression
159 → 161 passed. No old test changed or removed.

## H. Git
Branch phase-2. Fix round committed on the owner's "commit it" (D-012), not pushed. `git diff --check` clean. `docs/agentic/` not touched.

## I. Open items (none block), in ISS-032
- P2-T11/T12 must reuse the open task or use `INSERT … ON CONFLICT DO NOTHING`; otherwise a second checkout of a room fails the whole job.
- No `cancelled` status, and only #4 sets ready, so a task no longer needed stays open. P2-T11..T13 must plan for it.
- 0010 cannot be applied to a database that already has 2 open tasks for one room (none today).
- Later: a duplicate-task error → 409 without database details; optional `SET search_path` on guard functions.

## J. Recommendation
**READY FOR APPROVAL.** Two database rules, 2 tests, no new dependency.
