# Work Diary

One page that says what was done each day, in plain words.
Newest day at the top. Add to today's entry after every task. Never rewrite old days.

Detailed per-agent notes stay in logs/phase-N/YYYY-MM-DD-session.md. Task status stays in docs/PROGRESS.md.

Template for a new day:

```
## YYYY-MM-DD — Phase N

| What we added | How it helps | Proof |
|---|---|---|
| ... | ... | file, command or test |

**Problems:** ... (or "none")
**Waiting on the owner:** ... (or "nothing")
**Next:** ...
```

---

## 2026-12-11 — Phase 3

| What we added | How it helps | Proof |
|---|---|---|
| Removed the empty `specs/` folder (owner asked). It held only a one-line placeholder README | One less empty folder; nothing else used it. The test-plan helper makes it again if we use it | `git status`: `D specs/README.md`; grep found no code or test that reads it |

**Problems:** none
**Waiting on the owner:** approval to commit (nothing is committed yet); items from 2026-12-10 still open
**Next:** owner's Chrome test, then the Phase 3 gate.

## 2026-12-10 — Phase 3

| What we added | How it helps | Proof |
|---|---|---|
| Cleaner screens: My rooms, checklist, Start and Finish | A cleaner sees their rooms in order and cannot finish with a must-do item open | tests/test_tasks_api.py, tests/e2e/cleaning.spec.ts, P3-T13-3-*.png |
| Supervisor list (refreshes every 10 s) with Pass and Fail | A failed room goes back to the same cleaner; a passed room lets agent #4 decide | P3-T13-4-*.png, P3-T13-6-*.png |
| Manager screen with counts and "Guest checked out" | The manager starts the whole loop and sees "Ready" when agent #4 decides | P3-T13-1/2/7-*.png |
| One browser test for the whole loop, phone and desktop | Proves it works on the real app, database and worker | `HK_E2E_EVIDENCE=1 make e2e`: 20 passed |

| Phase 3 joined into the main folder (D-030) | One folder to open and test; no more copies to keep in step | `git status` in the main folder; D-030 |
| Next.js joined too (D-029): every web page is now Next.js | Matches the owner's rule; same screens, same tests | `npm run build` OK; `make e2e`: 20 passed |
| Two fixes after the join (ISS-041): no "1 Issue" badge and no badge over the Finish button | The cleaner's Finish button is fully visible on a phone | console check: only the expected 401 and 409; new screenshots P3-T13-*.png (26) |
| ISS-042 fixed: the manager card's "Ready" change was missed in the copy; copied again | The manager sees "Ready · Cleaner A1" when agent #4 decides | `make test`: 210 passed; `make e2e`: 20 passed; P3-T13-7-manager-ready-phone.png |
| Phase 3 test report (P3-T14) and combined review with the QA Army (P3-T15) | One place to see what passed and what is still open | docs/evidence/phase-3/TEST_REPORT.md, P3-T15-qa-report.md |
| ISS-044 fixed: Pass refused while restock is open (D-031). ISS-045 fixed: the success message gets keyboard focus | No room gets stuck; keyboard and screen-reader users hear the result | `make test`: 211 passed; `make e2e`: 20 passed; QA Army re-run |
| Saved on branch phase-3-main (7cc14e7). Compared the other session's fix in the old phase-3 worktree, saved its useful parts, then deleted the nextjs and phase-3 worktrees and the phase-3 branch | One main folder; nothing useful lost | docs/investigations/ISS-046.md and its patches; `git worktree list` |
| ISS-046 fixed (not committed): the supervisor can press Fail after Pass, so a passed room that stays Not ready goes back to the cleaner; only the newest task of a room can be inspected | No room is stuck after a Pass; an old task can never change a room | `make test`: 214 passed; `make e2e`: 20 passed; ISS-046-qa-report.md |
| Demo Hotel B removed (D-032, owner chose option C) | The demo has one hotel only; `make seed` gives 14 logins. Hotel-wall tests still make their own throwaway second hotel, so the safety proof stays | `make test`: 211 passed (3 Hotel B tests removed); `make e2e`: 18 passed (2 Hotel B tests removed) |

**Problems:** one flaky Log out step in an old browser test (ISS-038, fixed in the test). The evidence run in the worktree rewrote 6 Phase 1 screenshots; those were not copied to the main folder. Open: ISS-043 (one Phase 1 browser test failed once, then passed). ISS-044, ISS-045 and ISS-046 fixed. The database reviewer found the Pass/Fail lock order could clash with the worker (deadlock); fixed. A test helper made the same fake email twice; fixed.
**Waiting on the owner:** the owner's own Chrome test; approval to commit the ISS-046 code fix; whether a Ready room should show a Fail button on S-03; whether to delete the agentic worktree (other session).
**Next:** owner's Chrome test, then the Phase 3 gate.

## 2026-12-10 — Phase 2

| What we added | How it helps | Proof |
|---|---|---|
| Phase 1 committed (6e22689) on branch phase-1, with the ISS-021 fix | All Phase 1 work is saved in git | `git log` |
| Removed sub-phase 2.1 (mock PMS) from Phase 2, as the owner chose | Phase 2 is smaller and simpler | docs/DECISIONS.md D-020 |
| Phase 1 approved (D-021); Phase 2 started | Phase 2 tasks may now begin | `python3 scripts/check_phases.py` OK |
| P2-T04 plan (v2, five features only): events table, same-step save, no duplicates, hotel wall, status | Every "something happened" message is saved safely, once, with no guest data | docs/research/P2-T04-events-outbox.md |
| P2-T04 built (tests first): events_outbox table, add_event helper, hotel wall, status pending/sent/failed | An event is saved in the same step as the change, only once, and each hotel sees only its own | `make test` 65 passed; docs/evidence/phase-2/P2-T04-qa-report.md |
| P2-T05 built (tests first): jobs table in Postgres, add_job, next_job (two workers never take the same job), run_one, worker loop | Background work runs once, in the right hotel, and is never left behind by an undone change | 77 passed; docs/evidence/phase-2/P2-T05-qa-report.md |
| P2-T05 second QA round: fixed a MAJOR bug (one bad helper could freeze the job queue for every hotel) and a minor one (a job left waiting forever) | One broken agent can no longer stop all background work | `tests/test_jobs.py` 14 passed; full suite 87 passed; QA report §D items 5–7 |
| P2-T06 built: a new event adds one "route this" job in the same step; the same event twice adds none | The same message from the hotel system never starts the same work twice | `test_webhook_same_event_once` passes; docs/evidence/phase-2/P2-T06-qa-report.md |
| P2-T07 built: agent_runs table, log_run helper; add-only, hotel wall, a run can only point at its own hotel's event | Every agent run is written down: which agent, which event, result, when (safety rule 4) | 87 passed; `make check` passed; docs/evidence/phase-2/P2-T07-qa-report.md |
| QA fixes: finish time saved as the real time (ISS-025); constraint name matches the model (ISS-026); duplicate test removed | The log shows true times; the database matches the code | 0 model drift; ISSUES.md |
| Sub-phase 2.2 (events backbone) finished | Events, queue and run log are ready for the Orchestrator | docs/phases/phase-2.md |
| P2-T08 built (tests first): room occupancy, condition and 6 flags (DND, refused, make-up, late checkout, early arrival, VIP); add-only room history; `change_room()` | Every room change is saved with who, when and why, in one step; each hotel sees only its own rooms | 102 passed; `make check` passed; docs/evidence/phase-2/P2-T08-qa-report.md |
| P2-T08 QA fixes: flag changes named in the history reason; blank "who" refused; another hotel's event refused | The history cannot hide who made a change or what flag changed | tests/test_room_states.py; ISSUES.md ISS-028, ISS-029 |
| P2-T09 built (tests first): readiness rules R1–R6 per hotel, versioned, add-only; only R2 (photos) and R3 (inspection) can be off; seed v1 all on; `check_ready` gives Ready or Not ready + failed rules | A room can be Ready only when every rule of its hotel passes; the rule version is kept (safety rules 3 and 4) | 139 passed; `make check` passed; docs/evidence/phase-2/P2-T09-qa-report.md |
| P2-T09 QA fix: a rule set missing R2 or R3 was accepted by the database; now refused | A broken rule set can never be saved | 2 red tests → green; ISSUES.md lesson |
| D-025: the plan cut to one simple demo flow (owner approved all 10 decisions); phases 4–6 LATER; new P3-T18–T20; P2-T17 merged into P2-T16 | The project stays a small POC; every LATER task keeps its number so nothing is lost | docs/DECISIONS.md D-025, PLAN_ISSUES.md PI-30; `python3 scripts/check_phases.py` OK |
| P2-T10 built (tests first): the Orchestrator. 4 events (checkout, cleaning done, inspection passed, inspection failed) change the room, each with a history row; tasks table; only agent #4 may set Ready; a room change without history is refused | Every room change follows one fixed path and is written down; no event can hide an Out of order room | 159 passed; `make check` passed; docs/evidence/phase-2/P2-T10-qa-report.md |
| P2-T10 QA fixes: one bad job could freeze the queue (now it fails alone); the two guards were too strict (now only check what they must) | One broken agent cannot stop background work; normal edits are not blocked | 4 red tests → green; ISSUES.md ISS-028 fixed, ISS-032 |
| P2-T10 committed (97cca47, not pushed). Fix round, migration 0010: a sneaky second room change in the same step is now refused; a room can have only one open task | Room history cannot be skipped by mistake; no room gets two cleaning jobs at once | 2 red tests → green; 161 passed; `make check` passed; QA Army 4 × PASS |
| P2-T11 built (tests first): agent #2 gives each checked-out room one cleaning task with a priority (1 = first) and a reason (early arrival, VIP, departure, late checkout) | Cleaners will get the most urgent rooms first, and everyone can see why | 169 passed; docs/evidence/phase-2/P2-T11-qa-report.md; committed on owner's "commit P2-T11" (not pushed) |
| P2-T12 built (tests first): agent #1 gives each waiting room to the free cleaner with the fewest tasks (on shift today, under their limit), best room first, with a reason; failed inspection goes back to the same cleaner | The supervisor no longer hands out rooms by hand, and can see why each cleaner got each room | 181 passed; docs/evidence/phase-2/P2-T12-qa-report.md; not committed |
| P2-T12 QA fix: tasks left from yesterday did not count, so one cleaner could get too many rooms | No cleaner gets more rooms than their limit | 1 red test → green; ISSUES.md ISS-034 |
| P2-T13 built (tests first): agent #4 Room Readiness. After a cleaning or an inspection it checks the hotel's fixed rules; only then is the room Ready, and the front desk gets one "room ready" message. If not, it lists which rules failed | A room is never called Ready by guesswork; everyone sees exactly what is missing | 194 passed; `make check` passed; docs/evidence/phase-2/P2-T13-qa-report.md; not committed |
| P2-T13 QA fixes: a Pass after a Fail no longer counts without a new cleaning; a room id written in capitals is no longer missed | A rejected room cannot slip through as Ready | 2 red tests → green; ISSUES.md ISS-035 |
| P2-T14 proof test: one test runs the whole demo story: checkout → order → cleaner with a reason → Finish → Fail → back to the same cleaner → Finish → Pass → Ready | Shows the full POC flow works end to end on a real database | 195 passed; `make check` passed; docs/evidence/phase-2/P2-T14-qa-report.md; not committed |
| P2-T14 QA fixes: a second cleaner and exact reasons, so the test really fails if rework goes to the wrong cleaner | The proof cannot pass by luck | mutation check: broken rule → test fails |
| Owner decisions D-026 built (tests first): an Out of order / Out of service room gets no cleaner; a failed inspection or a blocking repair after Ready takes Ready away until every rule passes again | Cleaners are not sent to broken rooms; a room is never shown Ready after a problem is found | 202 passed; `make check` passed; docs/evidence/phase-2/P2-owner-fixes-qa-report.md; not committed |
| P2-T15: short Phase 2 test report (P2-T04 … P2-T14 + D-026): commands, counts per file, exit tests, safety rules, honest gaps | One page shows what the tests prove and what they do not | docs/evidence/phase-2/TEST_REPORT.md; 202 passed; P2-T15-qa-report.md; not committed |
| P2-T16: one combined review (code + security) of all Phase 2 code, main..phase-2 | An independent check before the phase gate; 2 small bugs found before any screen uses them | docs/evidence/phase-2/P2-T16-qa-report.md; ISS-037; both reviewers GO, 0 blockers; 202 passed; D-026 + P2-T15 committed as c63d514 (not pushed) |
| ISS-037 fix (owner: "go head"): a Pass on a room that is still dirty from rework no longer marks it Inspected; the app login can no longer move a task to another room (migration 0011) | The PMS will never be told a dirty room was inspected; a Ready task cannot be quietly moved to a different room | 2 red tests → green; 203 passed; `make check` passed; docs/evidence/phase-2/P2-ISS-037-fix-qa-report.md; not committed |
| Phase 2 approved by the owner (D-027). P2-T16 + ISS-037 fix committed (957559c). Postponed Phase 3 tasks marked skipped (D-025). main moved to Phase 2 on this computer | Phase 2 is closed; Phase 3 (screens) may start after the owner says "go" | `check_phases.py` OK; `make check` passed; docs/evidence/phase-2/P2-T18-qa-report.md; nothing pushed; gate notes committed on the owner's "commit" |

**Problems:** without the PMS link, plan lines 6, 35, 62 and 188 are not met (PI-29). Commit 26bdda0 had 1 failing test; fixed in commit 076e7b6. If migration 0006 already ran on the local database, downgrade to 0005 and upgrade again (ISS-026). Notes for P2-T10 in ISS-027.
**Waiting on the owner:** P2-T05 approved (2026-12-10); P2-T06 and P2-T07 approved and committed (not pushed); OK to restart the app (`make up`) to see the new worker start; push approval; when to add the PMS link back (PI-29).
**Next:** P2-T09 approved and committed (not pushed). Local demo DB reset (ISS-030); owner runs `make seed`. Then P2-T10 (Orchestrator) on the approved simple plan. P2-T08 approved and committed (a824ad8, not pushed).
**Next (D-025):** owner reviews the D-025 doc changes. After approval: P2-T10 to P2-T13 built to D-025. No code before that.
**Next (P2-T10):** owner reviews P2-T10 and says if it may be committed. Then P2-T11 (agent #2, cleaning order) on the owner's go.
**Next:** MAJOR-1 and M-1 (ISS-037) fixed. Owner answers Q1–Q3 (ISS-036) and says if P2-T16 + the fix may be committed. Then P2-T18 (Phase 2 close, Simple Report, STOP for the gate).
**Next (Phase 2 gate):** owner says "commit" for the gate notes (optional) and answers Q1–Q3 (ISS-036) when ready. Then Phase 3 starts with the small API (P3-T20) and the screens.
**Next (0010 fixes):** done. Owner: "commit it, per room is fine"; fix round committed. Then P2-T11 on the owner's go.
**Next (P2-T13):** owner reviews P2-T12 and P2-T13, answers the open questions (ISS-035) and says if they may be committed. Then P2-T14 on the owner's go.
**Next (P2-T14):** P2-T12 + P2-T13 committed (9b07e41, not pushed). Owner reviews P2-T14 and says if it may be committed. Then P2-T15 (short test report) on the owner's go.

---

## 2026-12-10 — Phase 1

| What we added | How it helps | Proof |
|---|---|---|
| Browser tests: 18 (9 tests × desktop and phone) | Each role logs in and out, sees only its own screen; hotel B cannot touch hotel A; wrong logins fail; accessibility checked on every screen | `make e2e` → 18 passed |
| Safe test data | Each run uses its own throwaway app and database; logins never go in a file, even when a test fails | ISS-024, leak test |
| Test report and 12 new screenshots | One page shows what was tested, the counts and what is not tested yet | docs/evidence/phase-1/TEST_REPORT.md |
| Owner skipped P1-T15, P1-T16, P1-T17 (end-of-phase reviews) | Phase 1 can go to the gate sooner; each task already had its own code and security review | docs/DECISIONS.md D-019 |

**Problems:** a reviewer's suggested fix for typed passwords in failure files did not work; found by testing it, fixed another way (ISS-024).
**Waiting on the owner:** review ISS-021; approve commit and push; choices on the Playwright helper agents and on adding browser tests to CI (ISS-023).
**Next:** P1-T15 code review, P1-T16 security review after approval.

---

## 2026-12-09 — Phase 1

| What we added | How it helps | Proof |
|---|---|---|
| QA Army: 8 check teams (reviewers for tests, security, database, screens, errors) | Every change is checked by independent reviewers before we call it done | .claude/agents/, .claude/skills/qa-army |
| `make check` | One command runs the phase-file check and all tests | `make check` |
| Safety rules: no removal without approval, risk levels, git safety | Nothing is deleted or changed in a risky area without asking you first | CLAUDE.md, D-012 to D-015 |
| This Work Diary | You can see each day's work on one page | docs/WORK_DIARY.md |
| Fake demo data (`make seed`): Demo Hotel A (50 rooms, 13 people) and Demo Hotel B (5 rooms, 6 people) | You can log in as every role and try the app with made-up data | `make seed`; tests/test_seed.py |
| Rooms table, with the hotel walls on and no delete | Each hotel sees only its own rooms; old rooms are kept for history | tests/test_rls.py, tests/test_migrations.py |
| Logins made at random and shown once | No password is kept in a file or in git | tests/test_seed.py (every printed login works) |
| Your choices recorded: D-016 approved; PI-27 Option A (D-017: each browser test run gets its own temporary database and random logins, kept in memory only) | Browser tests can log in without any password saved in a file, and real demo data is never touched | docs/DECISIONS.md D-016, D-017 |
| P1-T09 research started (website skeleton and login page) | Checks current versions and safe setup before any code is written | docs/research/P1-T09-web-skeleton.md |
| Website skeleton (P1-T09): email login page, names list with PIN pad for phones, lock message, 6 empty screens (one per role) with Log out | Everyone can log in and lands on their own screen; the base all later screens are built on | http://localhost:5173 after `make up`; docs/evidence/phase-1/P1-T09-*.png |
| Phone setup link (`make seed` prints one per hotel) | A phone opened once with the link remembers its hotel and shows the names list | `make seed` output |
| QA Army review of the website: 3 must-fix faults found and fixed (log out on a shared phone, back button and retry, .env kept out of the image) | Problems caught before you see them | docs/ISSUES.md ISS-005 to ISS-007; docs/evidence/phase-1/P1-T09-qa-report.md |
| Accessibility fixes: the screen reader and keyboard now land on each new screen's title, error messages say what to do next | Staff who use a keyboard or a screen reader do not get lost after a wrong PIN or the Back button | docs/ISSUES.md ISS-015; 23 new screenshots in docs/evidence/phase-1/ |
| Agent audit, step 1 (read only): project map, requirements, agent list, gap check | Shows which agent safety rules are planned, which are missing, and the top 11 risks, before any agent is built | docs/agentic/ (4 files) |
| Agent audit, step 2 (research only, in a separate worktree): safe values for loop limit, retries and human-review threshold; owner's GATE 1 answers recorded | Gives sourced numbers for the 3 open safety settings (AC-P1..P3) so the owner can decide | ../housekeeping-platform-agentic: docs/research/J-, K-, docs/agentic/RESEARCH.md, OWNER_DECISIONS.md |
| Agent audit, step 3 (design only, in the worktree): owner approved loop limit 10, retries 3/4/8, review threshold 90 (70–100) with a 5% random check, password-guessing protection in P7-T04; wrote the two GATE 2 design docs; owner approved GATE 2 (newer PMS update wins; a person's PMS change is never overwritten) | Fixes the 3 open safety numbers on paper; the PMS update can never be applied twice when its answer is lost; the unproven 50-photo check and older research mistakes are written down plainly | ../housekeeping-platform-agentic: docs/agentic/STANDARDS.md, ORCHESTRATION.md |
| Agent audit, step 4 (docs only, in the worktree): copied the approved numbers into 8 existing design docs, 3 research files and 3 helper skills; two review rounds, all fixes made; fixed 4 of the 5 older research mistakes (C1, C2, C3, C5) | Every design doc and helper now gives the same loop limit, retry counts, review threshold and no-duplicate PMS rules, so the builders cannot pick different numbers | ../housekeeping-platform-agentic: `git diff --stat` (14 files); docs/agentic/QA_REPORT-step4.md (READY FOR REVIEW); `python3 scripts/check_phases.py` OK; STANDARDS.md §16 status column |
| PIN typing field (ISS-016, owner approved): a masked box behind the PIN pad. The pad still works; a keyboard, paste and Enter now work too; the phone keyboard stays closed | Staff who use a keyboard or a screen reader can log in; a wrong PIN clears the box and puts the cursor back | docs/ISSUES.md ISS-016; docs/evidence/phase-1/ISS-016-qa-report.md; 23 retaken screenshots |
| Automatic checks on GitHub (CI, P1-T11): a recipe that runs all our checks on a clean GitHub computer after every push | A mistake is caught even if nobody runs the tests by hand; you see a green tick or red cross on GitHub | .github/workflows/ci.yml; dry run on a clean copy: 50 tests passed, website build passed. Not yet run on GitHub (needs a push, your approval) |
| Agent audit, step 5 (docs only, in the worktree): your 3 decisions written down (D-020: a "too many requests" answer (429) waits and retries within the 8-try limit; a "not logged in" answer (401) stops at once and renews the login or asks a person. D-021: P7-T04 is now size M); the 4 waiting docs updated; C4 fixed; 4 reviewers' fixes all made | The PMS update can never hammer the hotel system or keep retrying with a bad login; every design doc says the same thing | ../housekeeping-platform-agentic: docs/agentic/QA_REPORT-step5.md; `git diff --check` clean; `python3 scripts/check_phases.py` OK. You approved; your 3 answers saved as D-022; committed as 529efd9 on the agentic branch (not main, not pushed) |

**Problems:** lint, format and typecheck tools are not set up yet (show NOT AVAILABLE). Playwright needs a way to know the random logins (PI-27). The four waiting docs and correction C4 are now done in the worktree (step 5), not yet committed.
**Waiting on the owner:** review of P1-T09; approval to commit; owner is checking who made commit 5a29298. Decided: ISS-018 approved and fixed (PIN autocomplete off, PIN cleared after login and log out); docs/agentic old copies stay out of the Phase 1 commit.
**Next:** owner's approval to commit and push, so the first real CI run can prove "CI is green"; then P1-T12 (Playwright browser tests).

## 2026-12-08 — Phase 0 finished, Phase 1 started

| What we added | How it helps | Proof |
|---|---|---|
| Skills, design docs, 13 flows, traceability, phase files | Every plan line is traced to a design, screen, task and test | docs/FLOWS.md, docs/TRACEABILITY.md |
| Phase 0 approved by owner | Building could start | D-007 |
| Code folders (api, worker, web, tests) | One clear place for each part | P1-T01 |
| Docker Compose + Makefile | Start or stop the whole app with one command | `make up`, `make down` |
| Health check page | Shows the app and database are alive | http://127.0.0.1:8000/api/v1/health |
| First database tables | The base the rest of the app stores data in | P1-T04 |
| JSON logs with secrets hidden | Problems can be traced without leaking passwords or guest data | P1-T08 |
| Login (password, phone PIN with lock, reset) and roles | Only the right people see the right screens | P1-T05 |
| Hotel walls (row-level security) | One hotel can never see another hotel's data | P1-T06 |

**Problems:** none open.
**Next:** QA Army setup.

## 2026-12-07 — Phase 0

| What we added | How it helps | Proof |
|---|---|---|
| Saved the plan and working rules; plan issues list | One source of truth; gaps written down, not guessed | docs/PROJECT_PLAN.md, docs/PLAN_ISSUES.md |
| 12 project helper agents | Each kind of work has a specialist | .claude/agents/ |
| Research A to I + summary | Decisions are based on real sources | docs/research/, docs/RESEARCH_SUMMARY.md |
| Decision: no Ollama install or speed test | Saves time; your call | D-005 |

**Problems:** some tools were missing (pr-review-toolkit, context7 and others).
**Next:** design docs.
