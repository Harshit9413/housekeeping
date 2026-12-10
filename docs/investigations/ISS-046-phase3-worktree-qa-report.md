# ISS-039 fix — QA report

Date: 2026-12-10. Branch `phase-3`, worktree `housekeeping-platform-phase3`, all uncommitted (D-012). Owner approval: "go ahead, fix the bug" (fix (a) and (b) as proposed in ISS-039).

## A. Task summary

- BUG-1: a room that was passed but stayed Not ready (restock not ticked) was stuck. Now the supervisor sees it on the list, with a "Not restocked" badge, and can Fail it back to the cleaner.
- BUG-2: Fail after Ready gave 404. Now the API accepts it (D-026 F-2); agent #1 sends the task back as rework.
- Pass/Fail race (found while fixing): while the room is clean, Pass and Fail share the key `inspection:{done_id}`, so only the first counts. Once the room is inspected, Fail uses `fail:{done_id}` (one Fail per cleaning).

## B. File change table

| File | Created / modified | Why |
|---|---|---|
| api/tasks.py | modified (file is new in Phase 3) | `/inspections` lists passed-but-Not-ready rooms and returns restock_ok, passed; `inspect()` accepts Fail on an inspected room, locks task and room, key rule above |
| web/src/Supervisor.tsx | modified (new in Phase 3) | "Not restocked" badge, "Passed, but not Ready…" line, Pass hidden once passed |
| web/src/locales/en.json | modified | `inspect.notRestocked`, `inspect.notReady` |
| tests/test_tasks_api.py | modified (new in Phase 3) | 3 new tests: way out after Not ready and after Ready; old task refused; Pass and Fail before the worker |
| tests/e2e/cleaning.spec.ts | modified (new in Phase 3) | Story: Finish without restock → Pass → Fail → clean again → Pass → Ready; timeout 300 s |
| docs/evidence/phase-3/P3-T13-6b/6c/6d-*.png | created | Proof screenshots |
| docs/ISSUES.md, PROGRESS.md, WORK_DIARY.md, phases/phase-3.md, logs/phase-3/2026-12-10-session.md, P3-T13-qa-report.md | modified | Tracking |

No existing code, tests or features were removed.

## C. Functionality protection

- `make check`: 213 passed (210 before). All earlier tests still pass.
- `make e2e`: 20 passed (desktop + phone), same count as before.
- Safety rule 3 holds: Fail never sets Ready; only agent #4 sets Ready. Only a supervisor or manager can press Fail; the event records who.

## D. Tests run

| Check | Result |
|---|---|
| `make check` (pytest on real PostgreSQL + phase files) | 213 passed |
| `uv run pytest tests/test_tasks_api.py` | 9 passed (3 new failed first, then passed) |
| `HK_E2E_EVIDENCE=1 make e2e` | 20 passed |
| `tsc --noEmit` (web/) | no errors (lead-reviewer) |
| `git diff --check` | clean |
| lint / format / typecheck targets | NOT AVAILABLE |

## E. QA teams

| Team | Result |
|---|---|
| qa-verifier (functional, regression, integration) | PASS |
| database-reviewer | PASS — minor: lock order (task then room vs room then task in the worker; deadlock risk with 2 workers), no index for the LAST_DONE lookup; nit `e.hotel_id = t.hotel_id` |
| ui-accessibility-reviewer | PASS — N-1 medium (spoken "Room N passed" misleads when not restocked), L-8 Fail moves into Pass's spot, L-9 null restock_ok shows "Not restocked" |
| lead-reviewer (code quality) | PASS with fixes — docs (done now); merge clash with the main folder (see I) |
| senior-qa-tester | BLOCKED — cannot read the worktree folder (tool permission) |
| security-reviewer | BLOCKED — same |
| error-investigator | not needed (no failure) |

## F. Errors found

None in the final run. The Pass/Fail race was found and fixed during the work (tests first).

## G. Security and privacy

No new routes; same role checks and hotel wall. No secrets, guest data or photos. Security re-review is blocked (see E).

## H. Evidence

Screenshots: docs/evidence/phase-3/P3-T13-6b-supervisor-list-{desktop,phone}.png, P3-T13-6c-*, P3-T13-6d-*.

## I. Outstanding issues

- Senior QA and security reviews not run (read permission). Owner can run `/add-dir /home/harshit-jangid/projects/housekeeping-platform-phase3`, then I rerun them.
- **Merge clash:** the main folder uses ISS-039 for a service-worker bug and calls this bug ISS-044, fixed another way (refuse Pass while restock is open, `RESTOCK_OPEN`). Owner must choose one before the folders join.
- No Fail button for Ready rooms on S-03 (API only). S-03 spec lists no Ready rooms. Front desk / PMS not told when Ready is taken away (ISS-036 Q3).
- Database lock order, missing index, accessibility N-1, L-8, L-9, small test gaps: all in ISSUES.md ISS-039, not fixed (owner decides).

## J. Final recommendation

**READY WITH MINOR ISSUES** — two review teams could not run; owner decides on the merge clash.

## Simple summary

- WHAT: a supervisor can send a passed room back to the cleaner; the card says "Not restocked".
- WHY: a missed restock tick left a room stuck (ISS-039).
- HOW: small change in `inspect()` and the supervisor card, tests first.
- TESTING: 213 API tests, 20 browser tests passed.
- RESULT: the stuck room is fixed; owner choices are listed in I.
