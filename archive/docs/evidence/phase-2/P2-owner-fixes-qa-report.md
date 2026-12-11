# D-026 owner fixes — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (agent behaviour, readiness rules) · Owner: "start" (record the decisions, fix (a) and F-2 before P2-T15)

## A. Task summary

The owner's four answers are recorded in docs/DECISIONS.md D-026. Code changes:

1. **(a) Blocked rooms.** Agent #1 gives no cleaner to a task in an Out of order or Out of service room. This covers the first assignment, the waiting list and rework. The task waits as `pending` with the reason "room out of order or out of service: no cleaning".
2. **F-2 Ready taken back.**
   - A Fail after Ready sends the task back as rework (agent #1 now finds the newest Ready task too).
   - New Orchestrator route: `repair_requested` → agent #4. If the room is Ready and the repair blocks the room, R4 fails and the task becomes `not_ready`.
   - Ready comes back only when #4 passes every rule again, at the next Finish or Pass.
3. **F-3.** No code. A new Pass after a new Finish already works. There is no override button.
4. **Small change:** the `room_ready` event key is now `room_ready:{task}:{event id}`, so a second Ready after rework is sent again.

QA fixes (tests first): R4 counts only repairs that block the room (`blocks_room` not false; missing counts as blocking). Agent #1's run log now says which status the task came from (`from_status`).

## B. File change table

| File | Change |
|---|---|
| worker/agents/a01_assignment.py | Blocked-room check; rework finds the open task, else the newest Ready one; `from_status` in the output |
| worker/agents/a04_readiness/agent.py | Same task pick; repair on a Ready room is checked again; R4 honours `blocks_room` and `repair_done`; still-Ready gives no second message; new `room_ready` key |
| worker/orchestrator.py | 1 line: `repair_requested` → #4 |
| tests/test_assignment.py | 2 tests (the first runs for both blocked conditions) |
| tests/test_readiness.py | 4 tests: Fail after Ready, repair after Ready, repair that does not block, repair before Ready |
| docs/DECISIONS.md, ISSUES.md, EVENTS.md, AGENT_CONTRACTS.md | D-026; ISS-034/035 answered; new ISS-036; POC notes |
| docs/PROGRESS.md, phases/phase-2.md, WORK_DIARY.md, session log | Tracking |

## C. Functionality protection

Nothing was removed, renamed or turned off. No migration changed. Only #4 sets Ready (migration 0009 guard unchanged). All old tests still pass.

## D. QA Army

| Team | Result |
|---|---|
| qa-verifier | PASS. 201 passed; `make check` passed; `git diff --check` clean. 4 of 5 new tests fail without the change (the repair-before-Ready test is a guard) |
| database-reviewer | PASS. Reopening a Ready task cannot break the one-open-task index. Old 2-worker deadlock noted (Low) |
| lead-reviewer | PASS with fixes. Doc fixes done. Owner questions Q1, Q2. Nits: long lines, unused `note` |
| security-reviewer | Cleared after fix: `from_status` added (traceability). Owner question Q3. SQL injection, hotel walls, personal data: PASS. A throwaway test showed hotel B's events cannot touch hotel A |
| senior-qa-tester | GO. Fixed: #1 `blocks_room`. Others recorded in ISS-036 |
| ui-accessibility-reviewer | N/A (no screens) |
| error-investigator | N/A (no failing check) |

## E. Automated tests

- New tests first failed (red), then passed after the fix (green).
- `sg docker -c "uv run pytest -q"`: **202 passed** (195 before, +7 incl. the parametrised run), 0 failed, 0 skipped.
- `sg docker -c "make check"`: ALL RUN CHECKS PASSED. Lint, format and typecheck: NOT AVAILABLE.

## F. Security findings

One fixed: #1's run log did not say the task was taken from Ready (now `from_status`). No secrets, fake data only, no .env read.

## G. Regression

195 → 202 passed. The proof flow test (P2-T14) still passes with the new `room_ready` key.

## H. Git change report

- 5 code/test files and 4 design docs changed, plus tracking docs and this report.
- The session log's 19 blank-line changes are not mine and stay unstaged (D-026 b).
- Untouched: `docs/agentic/`, `docs/research/nextjs-migration.md`.
- Not committed (D-012). Nothing pushed.

## I. Outstanding items (none block)

ISS-036. Owner questions:
- **Q1** add a `repair_done` route (room back to dirty, new cleaning)?
- **Q2** should a room that becomes blocked also take away a task already given to a cleaner?
- **Q3** send a "no longer ready" message to the front desk and PMS?

## J. Final recommendation

GO. (a) and F-2 work and are tested. Next: P2-T15 (short test report), on the owner's go.
