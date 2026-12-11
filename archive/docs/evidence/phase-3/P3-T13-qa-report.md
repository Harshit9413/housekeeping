# P3-T13 QA report — Phase 3 POC screens (P3-T01–T03, T09, T13, T18–T20)

Date: 2026-12-10. Branch `phase-3`, worktree `housekeeping-platform-phase3`, all uncommitted (D-012).

## A. Task summary

Built the Phase 3 POC screens and their small API (D-025, D-028):
- Cleaner E-01 "My rooms" and E-02 checklist with Start / Finish. Finish is refused while a must-do item is open (server check, 409 CHECKLIST_OPEN).
- Supervisor list (refreshes every 10 s) with Pass / Fail.
- Manager room screen with counts and the "Guest checked out" button (the only way a task is made).
- Migration 0012 adds task statuses `cleaning` and `inspecting`. Seed gives cleaners today's shift (option A).
- One Playwright test of the whole loop (checkout → assign → start → finish refused → finish → fail → rework → pass → Ready) at desktop and phone size, with 26 screenshots.

## B. File change table

| File | Created / modified | Why |
|---|---|---|
| api/tasks.py | created | Cleaner, supervisor and manager routes (P3-T20); checklist in code (P3-T02) |
| api/main.py | modified | Plug in the tasks router |
| db/migrations/versions/0012_task_steps.py | created | Task statuses cleaning, inspecting |
| db/models.py | modified | Same statuses in the model |
| db/seed.py | modified | Cleaners get today's shift; flags on rooms 101–103 |
| web/src/Cleaner.tsx, Supervisor.tsx, Manager.tsx, ui.tsx | created | The screens and shared bits |
| web/src/App.tsx, RoleHome.tsx, api.ts, locales/en.json | modified | Route each role to its screen; strings |
| tests/test_tasks_api.py | created | API tests (roles, hotel wall, checklist, statuses, Ready on manager card) |
| tests/test_seed.py | modified | Shifts in the seed |
| tests/e2e/cleaning.spec.ts, helpers.ts | created | End-to-end loop at desktop and phone size |
| tests/e2e/seed.spec.ts, stack.ts | modified | Shared helpers moved to helpers.ts; ISS-038 wait for log out |
| docs/DECISIONS.md, ISSUES.md, PROGRESS.md, WORK_DIARY.md, phases/phase-3.md, logs/phase-3/2026-12-10-session.md | modified | D-028, ISS-038–042, tracking |
| docs/evidence/phase-3/P3-T13-*.png (26) | created | Proof screenshots |
| docs/evidence/phase-1/P1-T12-*.png (6) | modified | Side effect: the evidence run rewrote them (owner decides, see I) |

No existing files or functionality were removed. (Code moved from seed.spec.ts into helpers.ts; every test in seed.spec.ts still runs.)

## C. Functionality protection

- All 203 earlier pytest tests still pass (`make check`: 210 passed).
- All 18 earlier browser tests still pass (`make e2e`: 20 passed).
- Migration up/down/up checked by test_migrations (base ↔ head).
- Safety rule 3 holds: only agent #4 sets Ready (0009 trigger unchanged); the API never writes `ready`.
- Login, PIN, roles and hotel walls unchanged; every new route uses `require(role)` and `hotel_tx`.

## D. QA Army table

| Team | Result | Evidence |
|---|---|---|
| Functional (qa-verifier + senior-qa-tester) | **FAIL** | qa-verifier GO; senior QA **NO-GO**: BUG-1 HIGH stuck room, BUG-2 MEDIUM Fail after Ready gives 404 (ISS-039) |
| Regression (qa-verifier) | PASS | pytest 203 → 210, e2e 18 → 20, none removed or skipped |
| Security (security-reviewer) | PASS | GO. S1 CSRF on form posts (accepted risk D-010), notes N1–N7 (ISS-041) |
| API (senior-qa-tester) | PASS with lows | LOW-1..LOW-6 (ISS-042) |
| Database (database-reviewer) | PASS | GO. M1 missing index, L1, L2 (ISS-042) |
| Performance (senior-qa-tester, database-reviewer) | PASS | /rooms 8.7 ms at 50 rooms / 3000 tasks; no load test |
| Code quality (lead-reviewer) | PASS with fixes | GO. SF-1..SF-7, nits (ISS-042) |
| UI / accessibility (ui-accessibility-reviewer) | CONDITIONAL | 3 Medium (focus, status region, error place), 7 Low (ISS-040) |
| Integration (qa-verifier) | PASS | Real API + DB + worker in Docker; full loop at both sizes |
| Errors (error-investigator) | N/A | No failing check; ISS-038 flake already fixed and recorded |

## E. Automated test table

| Command | Before | After |
|---|---|---|
| `make check` (pytest on real PostgreSQL + phase checker + web build) | 203 passed | 210 passed, 0 failed, 0 skipped |
| `HK_E2E_EVIDENCE=1 make e2e` (Playwright, desktop + phone, axe) | 18 passed | 20 passed (twice); cleaning loop desktop 20.2 s, phone 33.0 s |
| `python3 scripts/check_phases.py` | OK | OK |
| `git diff --check` | clean | clean |

## F. Security findings

| Sev | Where | Finding | Fix |
|---|---|---|---|
| Medium | api/main.py (all POST routes) | S1: start / pass / fail / checkout accept a form post, so another site could post them (CSRF). Accepted risk under D-010 until now | Small middleware: refuse non-JSON POST/PUT/PATCH/DELETE (optionally check Sec-Fetch-Site) |
| Low | 0009 trigger | S2: a task can leave Ready without #4 (ISS-037 minor) | Extend the trigger |
| Info | api/tasks.py | N1 add `AND hotel_id=:h` in set_status (RLS already walls it); N2 add `source: manager` to the checkout event; N3 no audit_log row and no Fail reason; N4 /rooms is manager-only (spec also allows supervisor, front desk); N5 no cross-hotel cleaner/supervisor test; N6 f-strings safe; N7 no length limit on checklist ids | Later |

No secrets, guest data or photos in code, logs or tests. ISS-035 M1 handled (server sets checklist_ok / restock_ok).

## G. Regression report

Baseline (6efda06): pytest 203, e2e 18. Now: pytest 210, e2e 20. Nothing broke. One flaky old test fixed (ISS-038, test only). Side effect: 6 Phase 1 screenshots were rewritten by the evidence run.

## H. Git change report

`git status --short` (non-image lines; plus 26 new P3-T13 PNGs and 6 modified P1-T12 PNGs):
```
 M api/main.py
 M db/models.py
 M db/seed.py
 M docs/DECISIONS.md
 M docs/ISSUES.md
 M docs/PROGRESS.md
 M docs/WORK_DIARY.md
 M docs/phases/phase-3.md
 M logs/phase-3/2026-12-10-session.md
 M tests/e2e/seed.spec.ts
 M tests/e2e/stack.ts
 M tests/test_seed.py
 M web/src/App.tsx
 M web/src/RoleHome.tsx
 M web/src/api.ts
 M web/src/locales/en.json
?? api/tasks.py
?? db/migrations/versions/0012_task_steps.py
?? docs/evidence/phase-3/P3-T13-qa-report.md
?? tests/e2e/cleaning.spec.ts
?? tests/e2e/helpers.ts
?? tests/test_tasks_api.py
?? web/src/Cleaner.tsx
?? web/src/Manager.tsx
?? web/src/Supervisor.tsx
?? web/src/ui.tsx
```
`git diff --stat` (tracked files): 22 files changed, 205 insertions(+), 67 deletions(-) before this report and the ISS rows.
`git diff --check`: no output (clean).

## I. Outstanding issues

- **ISS-039 (HIGH, blocks):** BUG-1 — if the cleaner finishes without the restock tick, then Pass gives "not ready" and the room is stuck: Fail 404, not on the inspection list, Start 409, checkout 409. With R3 off it is wrongly marked Inspected. BUG-2 — Fail after Ready gives 404 (breaks D-026 F-2). Root cause: `inspect()` (api/tasks.py:114) only accepts `condition='clean'`, and one inspection per cleaning (`inspection:{done_id}`). Proposed fix (needs approval): (a) allow Fail on a Pass-ed room (inspected / not_ready / ready) with its own key; (b) show "Not restocked" on the supervisor card.
- ISS-040 (medium): accessibility M-1..M-3 and lows.
- ISS-041 (medium): CSRF S1 and security notes.
- ISS-042 (low): doc drift (API_SPEC, EVENTS, AGENT_CONTRACTS, DATA_MODEL), 'inspecting' overwritten by #4 in ~1 s, E-01/E-02 gaps (arrival time, "Not sent yet" badge, Pause) to record in D-028, P3-T20 names agent #3 (none exists), DB index, nits.
- Owner choice: keep or restore the 6 rewritten Phase 1 screenshots.
- Not yet synced into the main folder (another session is editing web/ there).

## J. Final recommendation

**BLOCKED — ACTION REQUIRED**

## Simple summary

- WHAT: Cleaner, supervisor and manager screens and their API for the demo loop.
- WHY: Phase 3 POC (D-025, D-028).
- HOW: FastAPI routes on the real database and worker; React screens; Playwright proof.
- FILES: see B.
- TESTING: pytest 210 passed, browser 20 passed, 26 screenshots.
- RESULT: The happy path works end to end. One real bug (ISS-039) can leave a room stuck; it needs the owner's OK to fix before this is ready.
