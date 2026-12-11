# ISS-046 fix — QA Army report (2026-12-10)

Owner's go (in chat): "go, fix ISS-046 and commit the docs". The docs were committed (d0e27c2). The code fix below is **not committed** (D-012).

## A. Summary

The supervisor can now press **Fail** after **Pass** when the room stays Not ready, and after Ready (D-026 F-2). The room goes back to the cleaner as rework. Pass and Fail work only on the **newest** task of a room, so an old task can never change a room. The supervisor list (S-03) also shows a passed room that is still Not ready. It shows the note "Passed, but still Not ready. Press Fail to send it back to the cleaner." and only the Fail button.

## B. Files changed

| File | Change |
|---|---|
| api/tasks.py | NEWEST guard and LAST_DONE (the newest Finish of this task) for `/inspections` and `inspect()`; Fail allowed on an Inspected room; event key `fail:<done id>` after a Pass, `inspection:<done id>` before; `passed` field in the list; `hotel_id` filter in LAST_DONE; lock order rooms then tasks |
| web/src/Supervisor.tsx | note for a passed room, Pass hidden, Fail kept on the right, linked to the note |
| web/src/locales/en.json | `inspect.notReady` text |
| tests/test_tasks_api.py | 3 new tests (+ role and cross-hotel checks); `other_hotel()` fake email fix |

No existing files or functionality were removed. Pass is still refused while restock is open (D-031).

## C. Protection

- Only agent #4 sets Ready (unchanged; database trigger from migration 0009).
- One Fail per cleaning after a Pass (unique key `fail:<done id>`); Pass and Fail on the same Clean room share one key, so only the first one counts (409 ALREADY_INSPECTED).
- Old tasks: refused with 404 (NEWEST guard).
- Other hotels, front desk, cleaner and maintenance: refused (403 or 404, tested).

## D. QA Army

| Team | Result | Notes |
|---|---|---|
| qa-verifier (functional, regression, integration) | PASS | 214 / 20 passed on the current code; 1 new test fails on the old code; 4 of 5 deliberate code breaks caught by the tests |
| senior-qa-tester | GO | F1–F6 below |
| security-reviewer | cleared after fixes | S-1 role and cross-hotel tests added; S-2 `hotel_id` filter added |
| database-reviewer | FAIL → fixed | F-1 lock order: a real 3-session test showed a deadlock (two database steps waiting for each other) with `OF t, r`; fixed with `OF r, t`, the worker's order |
| lead-reviewer | APPROVE with fixes | owner's go recorded, docs updated, `waiting == []` check added |
| ui-accessibility-reviewer | PASS | axe 0 problems; 48 px buttons; no side scrolling; Fail moved back to the right; `aria-describedby`; wording fixed |
| error-investigator | not needed | the one failing test (fake-email clash) was found and fixed directly |
| research | not needed | no new library or fact |

## E. Tests before and after

| Check | Before | After |
|---|---|---|
| `make test` | 211 passed | **214 passed**, 0 failed, 0 skipped |
| `make e2e` (desktop + phone) | 20 passed | **20 passed** |
| `npm run build`, tsc | OK | OK |
| `python3 scripts/check_phases.py` | OK | OK |
| health | ok | `{"status":"ok"}`; new note text found in the served page |

Test fix: `other_hotel()` built its fake email from the first 8 letters of a uuidv7. Those letters come from the clock, so two calls in one run gave the same email. It now uses the random end (`hex[-12:]`).

## F. Security

No new endpoint. Hotel wall (row-level security) holds on every table in the query (database plan checked). The only user value is the task id, sent as a bound parameter. No secrets or guest data in logs or tests. A deliberate removal of the extra `hotel_id` filter was not caught by any test (mutant E). The hotel wall already covers it, so this filter is a second lock, not the only one.

## G. Regression

All 211 earlier tests still pass. The cleaning e2e (checkout → clean → fail → clean again → pass → ready) passes on desktop and phone.

## H. Git

- `git diff --check`: clean.
- ISS-046 files: api/tasks.py, web/src/Supervisor.tsx, web/src/locales/en.json, tests/test_tasks_api.py, plus the docs (ISSUES, PROGRESS, WORK_DIARY, phase-3.md, TEST_REPORT, session log, this report).
- **Not mine, not touched:** at 18:57 another session changed db/seed.py, tests/test_seed.py, tests/e2e/helpers.ts, seed.spec.ts, stack.ts (Hotel B removed, D-032), and logs/phase-2/2026-12-10-session.md and docs/agentic/. My test counts above were taken before 18:57 and do not cover those changes.

## I. Outstanding

1. **Owner decision:** S-03 never lists a Ready room, so Fail after Ready works only through the API, not on a screen (senior QA F1, security N-3). This was the same in the other session's patch.
2. Fail has no "room is empty" check. A Ready room with a new guest could be Failed through the API. This matters only once PMS check-in exists (F2, N-2, database F-5).
3. No index for the newest-task and last-Finish lookups. Fine at POC size (F4, N-1, database F-2, F-3).
4. No "room is no longer ready" message to the front desk after a Fail on a Ready room (F6).
5. No browser test for the passed-but-Not-ready card (accessibility, senior QA).
6. The note says "Press Fail" even when the cause is photos (R2) or an open repair (R4) (F3).
7. A second supervisor's screen shows the old card until its 10 s refresh (F5).

## J. Verdict

**READY FOR APPROVAL** — the owner approves the code commit and decides item I-1.

WHAT: Fail after Pass or Ready, newest-task guard, passed card on S-03. WHY: no room stuck after a Pass; D-026 F-2. HOW: SQL guards in api/tasks.py, one card change, 3 tests. FILES: section B. TESTING: `make test` 214, `make e2e` 20, build OK. RESULT: all 8 teams pass or fixed; 1 owner decision open.
