# P2-T11 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (agent code that writes the tasks table) · Plan: docs/research/P2-T10-T13-orchestrator-agents.md (P2-T11) + D-025 (owner: "go P2-T11")

## A. Task summary

Agent #2 Cleaning Priority, built as a **simple POC** (code only, no AI, sends no events):

1. On `pms.checkout` the Orchestrator now runs agent #2 after it sets the room to vacant + dirty.
2. #2 reads the room's flags and gives a priority (1 = first) and a reason, from one pure rule:
   - early arrival → 1, "early arrival"
   - VIP → 1, "VIP"
   - late checkout → 3, "late checkout"
   - otherwise → 2, "departure"
3. It writes one `pending` task for the room. A second checkout reuses the room's open task (one open task per room, migration 0010) and refreshes its priority. It never touches the task's status, so it can never set Ready.
4. Each run is logged in agent_runs with `{task_id, priority, reason}` (the reason was added after QA, so no old reason is lost).

Not built, by the approved plan: DND / refused service, missing data, arrival times, rush (Phase 3, ISS-033 item 2).

## B. File change table

| File | Change |
|---|---|
| worker/agents/a02_priority.py | new: `priority()` (pure rule) and `run()` (reads flags, saves the task) |
| worker/orchestrator.py | 1 import; the `pms.checkout` route now lists `("agent:#2", a02_priority.run)` |
| tests/test_priority.py | new: 8 tests (6 rule cases, first checkout, second checkout) |
| docs/ISSUES.md | new ISS-033 (reviewer notes, including one must-handle for P2-T13) |

## C. Functionality protection

Nothing was removed, renamed or weakened. The Orchestrator's other 3 routes did not change. There is no new migration.

## D. QA Army

| Team | Agent | Result | Evidence |
|---|---|---|---|
| 1 Functional | qa-verifier, senior-qa-tester | PASS | 8 repo tests; 23 extra scratch tests (all flag combinations, reused task in each status, bad input) passed |
| 2 Regression | qa-verifier | PASS | 169 passed, 0 failed, 0 skipped (baseline 161) |
| 3 Security | security-reviewer | PASS (cleared) | 6 attack tests: the hotel wall holds (a room from another hotel → job failed, no task); bound SQL values; no AI; no guest data in agent_runs |
| 4 API | senior-qa-tester | N/A | no endpoint change |
| 5 Database | database-reviewer | PASS | ON CONFLICT matches the 0010 index; two checkouts at the same time → 1 task; the update never changes status or cleaner; no migration |
| 6 Performance | senior-qa-tester | PASS | 1 read by primary key + 1 upsert per checkout, no loop. No timing taken |
| 7 Code quality | lead-reviewer | PASS with fixes (done) | F1, F2, F4 fixed; F3 logged (ISS-033 item 1) |
| 8 Integration | qa-verifier | PASS | 30 orchestrator + priority tests passed |
| UI | ui-accessibility-reviewer | N/A | no screen |
| Errors | error-investigator | N/A | no failing check |

Fixes made after QA (tests first: 2 failed, 6 passed → 8 passed):
- F1: the second-checkout test now sets VIP between the checkouts and checks that the priority is refreshed (2 "departure" → 1 "VIP").
- F2 / N-1: each run's output now keeps its `reason`.
- F4: the tracking docs were updated, and the deferred must-never tests were logged (ISS-033 item 2).

## E. Automated tests

- `sg docker -c "make check"`: ALL RUN CHECKS PASSED, **169 passed** in 11.67s.
- Lint, format and typecheck: NOT AVAILABLE (no ruff or pyright set up).

## F. Security findings

None that block. The hotel wall, bound values, no AI, and the Ready guard (only #4 can set Ready) were all checked by tests.

## G. Regression

The full suite passed (169 tests). The 161 earlier tests still pass.

## H. Git change report

Branch phase-2. Changed: worker/orchestrator.py, docs/ISSUES.md, docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md. New: worker/agents/a02_priority.py, tests/test_priority.py, this report. `git diff --check` clean. Not committed (D-012). `docs/agentic/` belongs to another session and was not touched. The session log already had some blank-line changes I did not make; I left them and only added my section.

## I. Outstanding items (none block), in ISS-033

1. **For P2-T13:** a reused task that is `not_ready` stays `not_ready`. #4 must count only cleaning and inspection events that come after the room's newest checkout, with a test. This can't happen today, because nothing sets `not_ready` yet.
2. DND / refused / missing-data must-never tests: LATER (Phase 3).
3. Owner question for P2-T12: should a blocked room (out of order or out of service) get a cleaning task? R5 already stops a false Ready.
4. Tasks have no history table. agent_runs keeps every priority and reason.

## J. Final recommendation

READY FOR OWNER REVIEW. P2-T12 and P2-T13 not started; each needs its own "go".
