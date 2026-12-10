# Phase 2 test report (P2-T15)

Date: 2026-12-10. Branch: phase-2. Last commit: 16635d6 (P2-T14).
Scope: P2-T04 … P2-T14 (D-020), plus the D-026 owner fixes. The D-026 fixes are in the working copy but **not committed yet** (D-012). So these results are for commit 16635d6 plus the D-026 changes.
Short report, as agreed for the simple POC (D-025 item 8).

## 1. What was run

`sg docker -c` means "run the command with Docker rights in this terminal".

| Check | Exact command | Result |
|---|---|---|
| Phase files, backend tests, web build | `sg docker -c "make check"` | phase files PASS; **202 passed, 0 failed, 0 skipped** (pytest on real PostgreSQL 18, about 13 s); web build PASS; ALL RUN CHECKS PASSED |
| Backend tests, one by one | `sg docker -c "uv run pytest -q -rA"` | 202 passed (same count; per file in section 2) |
| Lint, format, typecheck | `make check` | NOT AVAILABLE (no tools set up) — not counted as a pass |
| Browser tests | `make e2e` | **Not run again.** Phase 2 added no screens. Not in `make check` or CI. |

No test is skipped or marked "expected to fail". (The word "skip" in the test files is only `# fmt: skip` or a test name.)

**Exit tests (all pass in this run):** 2.2 `test_webhook_same_event_once`; 2.3 `test_ready_blocked_when_R1_fails` … `R6`; 2.4 `test_only_agent_4_can_set_ready`, `test_rework_goes_to_same_cleaner`; 2.5 `test_checkout_to_ready_with_fail_and_rework`; same event twice: `test_same_event_twice_is_routed_once`, `test_ready_twice_same_event_once`.

Count history: 53 at the start of Phase 2 (P2-T04 report) → 65 (P2-T04) → 77 (T05) → 87 (T06 + T07) → 102 (T08) → 139 (T09) → 159 (T10) → 161 (0010 fix) → 169 (T11) → 181 (T12) → 194 (T13) → 195 (T14) → **202** (D-026 fixes).

## 2. What the tests prove

R1–R6 = the 6 fixed "is the room ready" rules: cleaning and checklist done, photos, inspection, no blocking repair, not out of order, restock done.

| Test file | Tests | Task | What it proves |
|---|---|---|---|
| test_events_outbox.py | 13 | P2-T04, T06 | Events are saved with the room change in one step. The same hotel event counts once (`test_webhook_same_event_once`). A hotel cannot add an event for another hotel. |
| test_jobs.py | 14 | P2-T05, T06 | The job queue (a to-do list the background worker works through): a job runs once. A failed job is marked failed and its changes are undone; it is **not** tried again (no retries in the POC, D-023). Two workers never take the same job. |
| test_agent_runs.py | 7 | P2-T07 | Every agent run is logged: which agent, output, time, and the event it ran for (one row per agent per event). |
| test_room_states.py | 15 | P2-T08 | Only allowed state values ("ready" is not a condition). Every change writes one history row, and history cannot be changed or deleted. Another hotel's event is refused. |
| test_readiness_rules.py | 36 | P2-T09 | Each rule R1–R6 failing alone gives "Not ready" with that rule named. All pass gives Ready. The rule version is stored. |
| test_orchestrator.py | 22 | P2-T10 | Events go to the right agents, and each event changes the room with a history row. A room change without a history row is refused. Only agent #4 can set Ready (`test_only_agent_4_can_set_ready`): the database refuses a change to Ready unless it says it comes from agent #4. This stops mistakes, not a deliberate attack (ISS-031 item 7). Another hotel's event changes nothing. |
| test_priority.py | 8 | P2-T11 | Agent #2 uses fixed code rules, no AI: early arrival or VIP = 1, departure = 2, late checkout = 3, each with a reason. A checkout makes one pending task; a second checkout reuses it. |
| test_assignment.py | 15 | P2-T12, D-026 | Agent #1 gives rooms to cleaners on shift, never across hotels, skips absent staff. Rework goes back to the same cleaner. **D-026:** Out of order / Out of service rooms get no cleaner (the task waits). |
| test_readiness.py | 17 | P2-T13, D-026 | Agent #4 sets Ready only when every rule passes. Another hotel's event does not count. **D-026:** a failed inspection or a blocking repair takes Ready away; the room must pass again. |
| test_proof_flow.py | 1 | P2-T14 | The whole demo flow in one test: checkout → priority → assignment → cleaning → failed inspection → rework to the same cleaner → pass → Ready. The task status, cleaner and reason are checked at each step. |
| test_migrations.py | 11 | Phase 1–2 | All migrations go up, down to empty and up again (1 test). 10 tests check rules the database enforces itself (unique names, valid values, password stored only as a hash). |
| test_rls.py, test_auth.py, test_seed.py, test_health.py, test_logs.py | 8, 20, 10, 2, 3 | Phase 1 | Still pass: hotel walls, login, seed, health, no guest names or database values in logs. |
| **Total** | **202** | | |

**A failing test does fail (mutation checks, P2-T14):** (1) In agent #1, `if same:` changed to `if False:` → the proof test failed (wrong cleaner reason). (2) An earlier mutation in agent #4's checkout check was caught by an earlier version of the proof test. Both changes were undone; `git diff` was clean after. Neither check was run again after the D-026 fixes.

## 3. Safety rules and test data

- **(1) No AI:** agents #1, #2 and #4 are code only. No AI calls in Phase 2.
- **(2) A person approves:** nothing in Phase 2 needs it; there is no override button (D-026 F-3).
- **(3) Only #4 sets Ready:** tested, with the limit in the test_orchestrator row above.
- **(4) Traceable:** every room change has a room-history row, and every agent run has an agent_runs row (output, reason). Gaps: agents write no audit_log row (ISS-035 N4); old task priorities and assignments are only in agent_runs (ISS-033 item 4).
- **Hotel walls:** the new Phase 2 tables and agents each have a test that another hotel's data does not count.
- **Test data:** every test run starts its own throwaway PostgreSQL in Docker (testcontainers) and deletes it after. The `make up` app and its data are never touched. Fake hotels, rooms and people only.

## 4. Screenshots and accessibility (axe)

None. Phase 2 is backend only (no new screens), so there is nothing to photograph and axe does not apply. Phase 1 screenshots and axe results are unchanged: [phase-1 TEST_REPORT](../phase-1/TEST_REPORT.md).

## 5. Known gaps (honest)

- **No PMS link** (PI-29, D-020). Events are put in by the tests, not sent by a hotel system. Plan lines 6, 35, 62, 188 are not met.
- **POC scope cut (PI-30, D-025).** Only agents #1, #2 and #4 (plus the Orchestrator) are built. Agent #3 and the screens come in Phase 3; #5–#12 are LATER. R2 (photos) is off for both demo hotels (rule set version 2). Today the demo flow is proven only by tests; nothing can be clicked yet.
- Two "must never" tests for agent #2 (no cleaning in a Do-Not-Disturb room; flag a room with missing data) are LATER, with the DND feature (ISS-033 item 2).
- Browser tests are not in `make check` or CI.
- Lint, format and typecheck are not set up (NOT AVAILABLE).
- The D-026 fixes are not committed yet (waiting for the owner).
- Open owner questions (ISS-036): Q1 a "repair done" route, Q2 take back a task already given when a room becomes blocked, Q3 a "no longer ready" message.
- Later items, none block the POC: ISS-030 … ISS-036 (for example: an unblocked room never gets a cleaner; the first "repair done" closes all repairs; the 0009 guard covers only moving into Ready).
- Only one worker runs in the demo. One test runs two workers at once (two threads in one process); the 2-worker lock wait (deadlock, ISS-034 item 2) is not tested.

## 6. QA Army

A–J reports, one per task: [P2-T04](P2-T04-qa-report.md), [P2-T05](P2-T05-qa-report.md), [P2-T06](P2-T06-qa-report.md), [P2-T07](P2-T07-qa-report.md), [P2-T08](P2-T08-qa-report.md), [P2-T09](P2-T09-qa-report.md), [P2-T10](P2-T10-qa-report.md), [P2-T11](P2-T11-qa-report.md), [P2-T12](P2-T12-qa-report.md), [P2-T13](P2-T13-qa-report.md), [P2-T14](P2-T14-qa-report.md), [D-026 owner fixes](P2-owner-fixes-qa-report.md). This report's own check: [P2-T15-qa-report.md](P2-T15-qa-report.md).
