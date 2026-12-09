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

**Problems:** lint, format and typecheck tools are not set up yet (show NOT AVAILABLE). Playwright needs a way to know the random logins (PI-27). Four docs (DATA_MODEL, DECISIONS, TEST_PLAN, TRACEABILITY) and correction C4 wait for the Phase 1 commit, because those files have unsaved Phase 1 edits.
**Waiting on the owner:** review of P1-T09; a choice on ISS-016 (add a hidden PIN typing field so a keyboard, paste and password managers work); whether docs/agentic goes in the next commit.
**Next:** P1-T11 CI (automatic test runs on every push), after the owner's "go".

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
