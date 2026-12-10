# P2-T15 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Small (docs only: one test report) · Owner: "go"

## A. Task summary

Wrote the short Phase 2 test report, docs/evidence/phase-2/TEST_REPORT.md (D-020, D-025 item 8). It covers P2-T04 … P2-T14 plus the D-026 owner fixes: exact commands, counts per test file, exit tests, safety rules, known gaps and links to every QA report. No code or test changed.

## B. File change table

| File | Change |
|---|---|
| docs/evidence/phase-2/TEST_REPORT.md | New |
| docs/evidence/phase-2/P2-T15-qa-report.md | New (this report) |
| docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md | Tracking |

## C. Functionality protection

Nothing removed, renamed or changed. Docs only.

## D. QA Army

| Team | Result |
|---|---|
| qa-verifier | Counts confirmed: `make check` ALL RUN CHECKS PASSED, 202 passed; `pytest -q -rA` 202 passed, 0 failed, 0 skipped, 0 xfail; all 16 per-file counts match; all links exist except this report (now written). Found 10 wrong or overstated lines (below). |
| lead-reviewer | Blocked on 1 false line (job retries), then "pass with fixes". Asked to add: PI-30 scope cut, the 2 LATER must-never tests for agent #2, a safety-rules block, the named exit tests, plain-word explanations. |
| senior-qa-tester, security-reviewer, database-reviewer | N/A: no code, test or database change. |
| ui-accessibility-reviewer | N/A: no screen. |
| error-investigator | N/A: nothing failed. |

**Fixed (all checked in the code before changing the report):**
1. "failed jobs retry" was false: there are no retries (db/jobs.py). Now says a failed job is not tried again.
2. "Only one worker in tests" clashed with the two-worker test. Fixed.
3. test_room_states: "only allowed state moves" → "only allowed state values".
4. test_orchestrator: "history cannot be changed" → "a room change without a history row is refused"; the Ready guard's limit (stops mistakes, not attacks, ISS-031 item 7) added.
5. test_priority: "due out" removed; real rules listed (early arrival/VIP 1, departure 2, late checkout 3).
6. test_proof_flow: "history at each step" removed (the test checks task status, cleaner and reason).
7. D-026: OOO/OOS rooms "get no cleaning task" → "get no cleaner (the task waits)".
8. test_migrations: up/down/up is 1 test; 10 check database rules.
9. test_agent_runs and test_logs wording narrowed to what is checked.
10. Mutation (2) was on an earlier version of the proof test; neither mutation was re-run after D-026.
11. Count history: start is 53 (per the P2-T04 report), and 87 is T06 + T07.
12. Added: exit tests, safety rules block, PI-30, LATER must-never tests, jargon explained.

## E. Automated tests

`sg docker -c "make check"` (run by me and by qa-verifier): phase files PASS, **202 passed**, 0 failed, 0 skipped, web build PASS, ALL RUN CHECKS PASSED. Lint, format, typecheck: NOT AVAILABLE. Same as before this task (no code change).

## F. Security findings

None. The report holds no secrets, logins or guest data.

## G. Regression

202 before, 202 after.

## H. Git change report

- New: TEST_REPORT.md and this report. Tracking docs edited (session log: append only).
- The session log's ~19 blank-line changes are not from this task and are left as they are.
- Untouched: `docs/agentic/`, `docs/research/nextjs-migration.md`.
- The D-026 fixes and this task are not committed (D-012). Nothing pushed.

## I. Outstanding items (none block)

- Owner questions Q1–Q3 (ISS-036) still open.
- Owner has not said yet if the D-026 fixes may be committed.
- Small doubt: the Phase 1 report says 50 tests, the P2-T04 report says 53 at the start of Phase 2 (likely the 3 ISS-021 tests; not checked on an old commit).

## J. Final recommendation

GO. The test report is honest and every claim was checked against a real test. Next: P2-T16 (one combined review), on the owner's go.
