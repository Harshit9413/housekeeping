# P2-T12 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (agent code that writes the tasks table) · Plan: docs/research/P2-T10-T13-orchestrator-agents.md (P2-T12) + D-025 (owner: "go P2-T12")

## A. Task summary

Agent #1 Room Assignment, built as a **simple POC** (code only, no AI, sends no events):

1. On `pms.checkout` the Orchestrator runs #1 after #2 has made the task. On `inspection_failed` it runs #1 for the rework.
2. #1 gives every waiting (`pending`) task of the hotel to a free cleaner, best first: priority, then floor, then room number.
3. Free = active cleaner, shift today (hotel's own date) that is not `absent`, and fewer tasks than their limit. Load = open tasks (even ones left from yesterday) + tasks finished today. Ties go to the lowest staff id. An empty limit gives no work.
4. Every choice has a reason, for example "fewest tasks today: 0 of 8". Rework goes back to the same cleaner ("rework after failed inspection"). If that cleaner is off shift, the task waits ("rework, first cleaner off shift; waiting for a free cleaner") and the run records who it was taken from.
5. Nobody free → the run is logged as `needs_review` "no cleaner free"; the task stays waiting.
6. One #1 run per hotel at a time (a database lock), so two runs can never push a cleaner over the limit.

## B. File change table

| File | Change |
|---|---|
| worker/agents/a01_assignment.py | new: `run()` and `give()` |
| worker/orchestrator.py | `pms.checkout` route: #2 then #1; `inspection_failed` route: #1 |
| tests/test_assignment.py | new: 12 tests |
| tests/test_priority.py | 1 line: its runs query now reads only agent #2's runs (no assertion changed) |
| docs/ISSUES.md | new ISS-034 (reviewer notes) |

## C. Functionality protection

Nothing was removed, renamed or weakened. #2's behaviour did not change. No migration.

## D. QA Army

| Team | Agent | Result | Evidence |
|---|---|---|---|
| 1 Functional | qa-verifier, senior-qa-tester | FAIL → fixed | BUG-1 (B1) found by 3 teams: tasks made yesterday did not count, a limit-1 cleaner got 4 tasks. Fixed + test |
| 2 Regression | qa-verifier | PASS | 177 passed before fixes; 181 after |
| 3 Security | security-reviewer | PASS with fixes (done) | hotel wall holds (5 probes); bound SQL values; no names or guest data in agent_runs; #1 never writes Ready |
| 4 API | senior-qa-tester | N/A | no endpoint |
| 5 Database | database-reviewer | FAIL → fixed | B1 as above; timezone, walls, grants pass |
| 6 Performance | senior-qa-tester | PASS (POC) | 300 waiting tasks, 30 cleaners: 1.24 s in one run |
| 7 Code quality | lead-reviewer | FAIL → fixed | B1, S1 (order test too weak), S2 (no reason on unassign), N1, N2, N5 fixed |
| 8 Integration | qa-verifier | PASS | orchestrator + priority + assignment tests pass together |
| UI | ui-accessibility-reviewer | N/A | no screen |
| Errors | error-investigator | N/A | the bug was found and proven by the reviewers |

Fixes after QA (tests first; the new overnight test fails on the old code, passes on the fix):
- B1: the load counts open tasks + tasks finished today, not "made today". Test `test_assignment_counts_tasks_left_from_yesterday`.
- S1: the order test now has a late room on a lower floor and two rooms on one floor, so priority-before-floor and the number order are both checked (catches the QA mutants M12, M13, M14).
- S2 / S3: a rework taken off a cleaner gets a reason, and the run output keeps `unassigned: {task_id, from_staff_id}`. Test `test_rework_waits_with_reason_when_nobody_is_free`.
- BUG-3 / N1: rework of a task that never had a cleaner says "rework; …". Test added.
- N2 / S4: both UPDATEs also filter on hotel_id.
- N5: no-limit test checks `needs_review`; inactive staff added to the skip test; cross-hotel test added (security N1).

## E. Automated tests

- `sg docker -c "uv run pytest -q tests/test_assignment.py"`: 12 passed.
- `sg docker -c "make check"`: ALL RUN CHECKS PASSED, **181 passed**.
- Lint, format and typecheck: NOT AVAILABLE (no ruff or pyright set up).

## F. Security findings

None that block. Fixed: S3 (traceability on unassign), S4 (hotel_id filter). Logged in ISS-034: S1 deadlock with 2+ workers, S2 blocked rooms, N2 rework skips a lowered limit, N3 lock key form.

## G. Regression

Full suite 181 passed (177 before the fix round, 169 before P2-T12).

## H. Git change report

Branch phase-2. Changed: worker/orchestrator.py, tests/test_priority.py, docs/ISSUES.md, docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, docs/research/P2-T10-T13-orchestrator-agents.md, logs/phase-2/2026-12-10-session.md. New: worker/agents/a01_assignment.py, tests/test_assignment.py, this report. `git diff --check` clean. Not committed (D-012). Not touched: `docs/agentic/` and `docs/research/nextjs-migration.md` (other sessions). The session log has blank-line changes I did not make; left as they are.

## I. Outstanding items (none block), in ISS-034

1. **Owner question:** should a room that is Out of order / Out of service get a cleaner? Today it does (the room stays blocked; R5 stops a false Ready).
2. Deadlock with 2+ workers (proven in scratch, not reachable: 1 worker today). Fix when a 2nd worker is added: `SKIP LOCKED`, or take the hotel lock at the start of the route.
3. `inspection_failed` after the task is already Ready: #1 logs `needs_review` "no open task"; nobody is sent (P2-T13 area).
4. Later: index on tasks(hotel_id, staff_id); one query instead of one per task; night shifts across midnight; limit per shift not per day; a bad time_zone text; rework ignores a lowered limit; two-number lock key.

## J. Final recommendation

READY FOR OWNER REVIEW. P2-T13 not started; it needs its own "go".
