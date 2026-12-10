# P3-T15 QA report: Phase 3 cleaning loop + Next.js, joined in the main folder

Date: 2026-12-10. Folder: main (D-030). Branch: phase-2, base 6efda06. Nothing committed (D-012).

## A. Task summary

One combined review (D-025: code + security) of everything the main folder now holds on top of 6efda06:
- the Phase 3 cleaning loop (cleaner My rooms + checklist + Start/Finish, supervisor Pass/Fail, manager "Guest checked out", small API, migration 0012), copied from the phase-3 worktree (D-030);
- the move of the web app from Vite to Next.js (D-029), copied from the nextjs-web worktree;
- the ISS-041 fixes (Next.js badge, address-bar cleanup) and the ISS-042 fix (missed copy of the D-028 "Ready" change).

## B. File change table

| File | Created / modified | Why |
|---|---|---|
| api/tasks.py, api/main.py | created / modified | P3-T20 small API: my tasks, Start, tick, Finish, Pass/Fail, rooms list, checkout button |
| db/migrations/versions/0012_task_steps.py, db/models.py | created / modified | task statuses cleaning and inspecting, checklist ticks |
| db/seed.py | modified | demo cleaners on shift for the loop |
| web/src/Cleaner.tsx, Supervisor.tsx, Manager.tsx, ui.tsx | created | the three Phase 3 screens |
| web/src/App.tsx, PinLogin.tsx, RoleHome.tsx, UpdateBar.tsx, api.ts, locales/en.json | modified | role screens, Next.js, ISS-041 |
| web/src/app/ (layout.tsx, page.tsx), next.config.mjs, postcss.config.mjs, sw-build.mjs, sw.js, public/manifest.webmanifest | created | Next.js app and the hand-written service worker (D-029) |
| web/index.html, web/src/main.tsx, web/vite.config.ts | **deleted** | replaced by Next.js (D-029, owner asked "build all this in Next.js"). package-lock.json lost the Vite packages, which is most of the 6524 deleted lines |
| web/package.json, package-lock.json, tsconfig.json, Dockerfile, .dockerignore | modified | Next.js build and run |
| tests/test_tasks_api.py, tests/e2e/cleaning.spec.ts, tests/e2e/helpers.ts | created | API tests and the browser test |
| tests/test_seed.py, tests/e2e/seed.spec.ts, tests/e2e/stack.ts | modified | 1 new seed test; e2e stack runs Next.js |
| docs (DECISIONS D-028–D-030, ISSUES ISS-038–045, PROGRESS, phase-3.md, PHASES, ARCHITECTURE, TECH_STACK, CLAUDE.md, WORK_DIARY, session log, research/nextjs-migration.md, frontend skill) | modified / created | records |
| docs/evidence/phase-3/ (26 PNG, TEST_REPORT.md, P3-T13-qa-report.md, this file), docs/evidence/phase-2/nextjs-migration-*.md | created | proof |

Only the three Vite files above were removed, as part of the approved Next.js move (D-029). No other existing files or functionality were removed.

## C. Functionality protection

- Phase 1: login (email + PIN), hotel walls, seed, health: test_auth, test_rls, test_seed, test_health all pass; seed.spec.ts browser tests pass (one flaky once, ISS-043).
- Phase 2: agents #1, #2, #4, the Orchestrator, readiness rules and the proof flow: all their tests pass unchanged (203 → 210, none lost).
- Offline update bar and service worker still work after the move (nextjs-migration-proof.md).
- The worktrees are kept, not deleted (owner rule 8).

## D. QA Army table

| # | Team | Result | Evidence |
|---|---|---|---|
| 1 | Functional | PASS | qa-verifier: make test 210, make e2e 20 |
| 2 | Regression | PASS | 210 = baseline 210, 20 = 20; one flake on rerun (ISS-043) |
| 3 | Exploratory (senior-qa-tester) | **NO-GO until owner decides ISS-044** | restock dead end; minors in I |
| 4 | API | PASS | 401 error shape matches API_SPEC §1.1; 400/404/409 tested in test_tasks_api.py |
| 5 | Security | PASS | security-reviewer; 51 targeted tests; npm audit 0 |
| 6 | Database | PASS | up/down/up on a throwaway DB; RLS FORCE on tasks; bound SQL parameters |
| 7 | UI / accessibility | PASS with 1 major | axe 0 on 8 screens at 320 and 412 px; ISS-045 focus lost |
| 8 | Integration / lead | PASS after ISS-042 fix | lead-reviewer found the missed copy; fixed and retested |

## E. Automated test table

| Command | Before (6efda06) | Now |
|---|---|---|
| `make test` | 203 passed | **210 passed**, 0 failed, 0 skipped |
| `make e2e` | 18 (Phase 1) | **20 passed** (run 2; run 1: 19 + 1 flaky) |
| `HK_E2E_EVIDENCE=1 … cleaning.spec.ts` | — | 2 passed, 26 PNG |
| `cd web && npx tsc --noEmit && npm run build` | Vite build | PASS (Next.js) |
| `python3 scripts/check_phases.py` | OK | OK |
| `make check` | ALL RUN CHECKS PASSED | ALL RUN CHECKS PASSED (lint/format/typecheck NOT AVAILABLE) |

## F. Security findings

None blocking. security-reviewer: PASS.

| Severity | Where | Finding | Suggested fix |
|---|---|---|---|
| minor | web/package.json:7 | `next dev -H 0.0.0.0` listens on all addresses inside the container; Docker publishes it on 127.0.0.1 only | keep, or `-H 127.0.0.1` outside Docker |
| minor | web/src/PinLogin.tsx:14 | a `?hotel=` link silently switches the phone's saved hotel | ask "Switch hotel?" first |
| later | web/next.config.mjs | no CSP or other security headers | add with the real host |
| later | api/tasks.py | Start/Finish/Pass/Fail write no audit_log row; no task history table (rule 4 is met by room history + events only) | add audit rows |

## G. Regression report

Backend: 203 → 210, every old test still passes. Browser: 18 → 20, every old test still passes (one Phase 1 test flaked once, then passed twice: ISS-043). Build: Vite replaced by Next.js, same screens, axe 0.

## H. Git change report

```
git diff --stat (tracked):  33 files changed, 2031 insertions(+), 6524 deletions(-)
git diff --check:           clean
untracked (new):            api/tasks.py, db/migrations/versions/0012_task_steps.py, tests/test_tasks_api.py,
                            tests/e2e/cleaning.spec.ts, tests/e2e/helpers.ts, web/src/{Cleaner,Manager,Supervisor,ui}.tsx,
                            web/src/app/, web/{next.config.mjs,postcss.config.mjs,sw-build.mjs,sw.js},
                            web/public/manifest.webmanifest, docs/research/nextjs-migration.md, evidence files, 26 PNG
not ours (other session):   docs/agentic/, logs/phase-2/2026-12-10-session.md (untouched)
```

## I. Outstanding issues (owner decides; nothing fixed unasked)

| Severity | Issue | Where |
|---|---|---|
| fixed | ISS-044: room stuck after Pass with restock unticked. Owner chose: refuse Pass (D-031) | api/tasks.py inspect() |
| fixed | ISS-045: keyboard focus lost after Pass / "Guest checked out" | ui.tsx Done, Cleaner.tsx |
| minor | RESTOCK_OPEN message has no room number; S-03 does not show restock | en.json; Supervisor.tsx |
| minor | Success box may be read twice by a screen reader (check with NVDA by hand) | ui.tsx Done |
| minor | "Waiting for inspection" never shows: `inspecting` lasts ~1 s, then #4 sets not_ready | worker a04 agent.py:175 |
| minor | Second Finish or Start on another phone says "Press Start first"; the screen does not reload after a 409 | tasks.py:81,95; Cleaner.tsx:79 |
| minor | Bad `?hotel=` ignored with no message; blocked storage drops the link; deviceId() unguarded | PinLogin.tsx:14,23-27; App.tsx:19 |
| minor | "Sending…" stays forever if the worker job fails | ui.tsx:44-48 |
| minor | Expired login shows "Something went wrong" (NOT_LOGGED_IN/FORBIDDEN not mapped) | api.ts:36 |
| minor | Restock checkbox shrinks to 22 px at 320 px (needs `shrink-0`) | Cleaner.tsx:112 |
| minor | `FOR UPDATE OF t, r` locks task then room; Orchestrator locks room first; a deadlock could give a 500 | tasks.py:117 |
| minor | Misleading comment; 0012 downgrade has no warning, no updated_by/at, needs superuser | db/models.py:261; 0012 |
| low | ISS-043 flaky Phase 1 browser test | seed.spec.ts:71 |
| later | "Why first" reason is English-only; page title fixed | worker a02_priority.py:15-18; layout.tsx:6 |
| later | Manager on a phone: 50 cards, room numbers are not headings | Manager.tsx:62 |
| later | No index on events payload task_id, tasks.staff_id, staff.user_id; no unique shift per day | models.py |
| later | Not tested: Finish twice, two phones, bad `?hotel=`, blocked storage | tests |

## J. Final recommendation

**READY FOR REVIEW** (was BLOCKED): ISS-044 and ISS-045 are fixed (see addendum). Still needed from the owner: test the screens in Chrome (D-028), choose the branch name and approve the commit.

## Addendum — ISS-044 and ISS-045 fixes (2026-12-10)

- Checks: `make test` 211 passed; `make e2e` 20 passed; evidence rerun 2 passed (screenshots retaken); `npx tsc --noEmit` OK; `npm run build` OK; `git diff --check` clean.
- qa-verifier: PASS. senior-qa-tester: GO (added test_newest_finish_decides_restock). security-reviewer: cleared (bound SQL parameter, hotel wall holds; added "cleaner cannot Pass" check). ui-accessibility-reviewer: MAJOR-1 fixed (cleaner success box moved above both pages); 2 minors left (above). lead-reviewer: pass with doc fixes (done). database-reviewer: not run, no database change.
