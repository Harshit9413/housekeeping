# Phase 3 test report (P3-T14)

Date: 2026-12-10. Folder: the main folder (D-030). Branch: phase-2. Last commit: 6efda06 (Phase 2 gate).
Scope: the Phase 3 cleaning loop (P3-T01–T03, P3-T09, P3-T18–T20, P3-T13) and the move of the web app to Next.js (D-029). All of it is in the working copy and **not committed yet** (D-012).
Short report, as agreed for the simple POC (D-025 item 8).

## 1. What was run

| Check | Exact command | Result |
|---|---|---|
| Backend tests | `make test` | **214 passed, 0 failed, 0 skipped** (after the ISS-046 fix; was 211 after ISS-044/045, 210 before) (pytest on a throwaway PostgreSQL 18, about 15 s) |
| Phase files | `python3 scripts/check_phases.py` | OK |
| All checks in one go | `make check` | ALL RUN CHECKS PASSED (QA verifier run). Lint, format, typecheck: NOT AVAILABLE, not counted as a pass |
| Web type check and build | `cd web && npx tsc --noEmit && npm run build` | PASS: Next.js static export, `sw.js: 26 files` |
| Browser tests, desktop + phone | `make e2e` | **20 passed** (run 2). Run 1: 19 passed, 1 failed (seed.spec.ts:71, a Phase 1 wrong-password test; flaky, ISS-043). The QA verifier's run: 20 passed |
| Screenshots | `HK_E2E_EVIDENCE=1 flock /tmp/hk-e2e.lock npx playwright test tests/e2e/cleaning.spec.ts` | 2 passed; 26 screenshots saved (section 4) |
| Database steps up, down, up | `tests/test_migrations.py` (part of `make test`) | PASS, includes migration 0012 |
| Live app | `curl` 127.0.0.1:8000/api/v1/health and 127.0.0.1:5173/ | 200 `{"status":"ok"}`; 200 (Next.js page); 5173/api/v1/health also 200 (the /api pass-through works) |

Count history: 203 at commit 6efda06 → **210** (6 in test_tasks_api.py, 1 in test_seed.py).

## 2. What the tests prove

| Test file | Tests | Task | What it proves |
|---|---|---|---|
| test_tasks_api.py | 6 | P3-T20, T18, T19 | Full loop by API: checkout → task to a cleaner → Start → tick → Finish → Pass → Ready, with Ready shown on the manager card (D-028). Fail sends the room back to the **same** cleaner. Unticked restock keeps the room Not ready. Checkout twice gives 409; bad input gives 400. Roles: a cleaner cannot Pass, a supervisor cannot Start. Another hotel gets 404. A cleaner sees only their own tasks. |
| test_seed.py | 11 (1 new) | P3-T19 | The demo data is ready for the cleaning loop: cleaners on shift and Clean, occupied rooms. |
| cleaning.spec.ts (browser) | 1 × 2 sizes | P3-T13 | In a real browser, desktop and Pixel 7 phone: manager presses "Guest checked out" → the cleaner sees the room → Finish is refused until every Must do is ticked → Finish → supervisor Fail → same cleaner cleans again → Pass → manager card shows "Ready · cleaner". |
| All Phase 1 and 2 files | 192 + 19 browser | Phase 1–2 | Still pass: login, hotel walls, seed, agents, readiness rules, proof flow. |

## 3. Safety rules and test data

- **(1) No AI:** the Phase 3 screens and API use no AI. Agent #3 (inspection) is a person pressing Pass or Fail.
- **(2) A person approves:** inspection is done by the supervisor.
- **(3) Only #4 sets Ready:** the API never writes Ready. It sends events, and agent #4 decides (test_full_loop_checkout_to_ready).
- **(4) Traceable:** every room change has a room-history row and an event. Gap: Start, Finish, Pass and Fail write no audit_log row (in P3-T15 report, Later).
- **Hotel walls:** test_roles_and_hotel_walls.
- **Test data:** fake hotels, rooms and people only. Each test run uses its own throwaway database. The e2e uses its own stack (port 5174) and never touches the `make up` app.

## 4. Screenshots and accessibility (axe)

26 screenshots in this folder, named `P3-T13-<step>-<screen>-<desktop|phone>.png`: 1 manager before, 2 manager assigned, 3 cleaner's My rooms → before Start → Finish refused → after Finish, 4 supervisor list, 5 cleaner again after Fail, 6 supervisor list, 7 manager with **"Ready · Cleaner A1"** (checked by eye 2026-12-10, after ISS-042).

axe (WCAG 2.2 AA) by the ui-accessibility-reviewer: **0 problems** on 8 screens at 320 px and 412 px wide. No side scrolling. Buttons are at least 48 px. One major (focus lost after Pass, ISS-045, now fixed) and two minor findings are in [P3-T15-qa-report.md](P3-T15-qa-report.md).

## 5. Known gaps (honest)

- ISS-044 fixed: Pass is refused while restock is open (D-031). No browser test shows the RESTOCK_OPEN message on screen yet (backend tests cover it).
- ISS-046 fixed: Fail works after Pass or Ready, only on the newest task. S-03 shows a passed-but-Not-ready room with only Fail. No browser test for that card yet (backend tests cover it). S-03 never shows a Ready room (owner to decide).
- ISS-043: one flaky Phase 1 browser test.
- The e2e covers the main path plus one Fail. Not tested: Finish twice, two phones at once, a bad `?hotel=` link, blocked browser storage.
- The owner has not yet tested the screens personally in Chrome (D-028 asks for this).
