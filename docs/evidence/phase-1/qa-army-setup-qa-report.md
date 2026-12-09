# QA report: QA Army setup (branch qa-army-setup, not committed)

Date: 2026-12-08. Checked by 5 QA agents. This session could not load the project agents (it started outside the project folder), so each check ran as a general-purpose agent that followed its file in .claude/agents/ as its role. All 5 were read-only.

## A. Task summary

Set up the "QA Army" in this project: 8 check teams, safety rules in CLAUDE.md, 5 new agents, the qa-army skill, `scripts/check.sh` + `make check`, error records in docs/ISSUES.md, ARCHITECTURE §9, and decisions D-012 to D-015. No application code.

## B. File change table

| File | Created / modified | Why |
|---|---|---|
| scripts/check.sh | created | One command for all real checks; exits non-zero on any failure |
| Makefile | modified | `check` target |
| .claude/skills/qa-army/SKILL.md | created | Teams, real commands, error record, A–J report |
| .claude/agents/qa-verifier.md, senior-qa-tester.md, database-reviewer.md, ui-accessibility-reviewer.md, error-investigator.md | created | QA Army agents |
| .claude/agents/security-reviewer.md, lead-reviewer.md | modified | "QA Army role" sections (D-015 reuse) |
| .claude/agents/project-manager.md | modified | Commit only when owner asks (D-012) |
| .claude/skills/project-conventions/SKILL.md, logging-and-progress/SKILL.md | modified | D-012, D-013 |
| CLAUDE.md | modified | Real run commands; "QA Army and safety rules" section |
| docs/ARCHITECTURE.md | modified | §8 rows, new §9 |
| docs/DECISIONS.md | modified | D-012 to D-015 |
| docs/ISSUES.md | modified | Error record fields, Lessons learned |
| docs/evidence/phase-1/qa-army-setup-qa-report.md | created | This report (D-014) |

No existing files or functionality were removed. Seven old lines were replaced (stale "Phase 0" run note and four "commit after every task" lines), all approved by the owner (Q1, Q5). lead-reviewer judged each one.

## C. Functionality protection

- `git status --porcelain -- api worker db web tests docker-compose.yml pyproject.toml uv.lock` → empty (qa-verifier, security-reviewer, database-reviewer, senior-qa-tester).
- Full test suite still 37 passed (qa-verifier). DB tests 13 passed (database-reviewer).
- CLAUDE.md "The 4 safety rules" and "Also never" unchanged (security-reviewer).
- docs/PROJECT_PLAN.md untouched: `git diff --quiet` passes (lead-reviewer).

## D. QA Army table

| # | Team | Result | Evidence |
|---|---|---|---|
| 1 | Functional | PASS | `bash -n scripts/check.sh` exit 0; file is executable. 18 cases with fake uv/python3/docker: every failure gave `FAIL` + `SOME CHECKS FAILED` + exit 1 (make: exit 2); NOT AVAILABLE never counted as PASS. All documented commands and paths exist (`api/main.py:63` health route). |
| 2 | Regression | PASS | `sg docker -c "make check"` → `37 passed in 9.42s`, `ALL RUN CHECKS PASSED`, exit 0. Same as baseline. |
| 3 | Security | PASS (4 notes) | No secrets in diff or new files. check.sh: quoted paths, no eval, no env values printed. No rule weakened. Privacy-law line backed by PROJECT_PLAN.md:247. |
| 4 | API | N/A + 1 doc FAIL | No API code changed (diff empty). Error shape is in API_SPEC **§1.1** (docs/API_SPEC.md:27), but the new text says §2 (§2 is Login). |
| 5 | Database | PASS | `uv run pytest -q tests/test_migrations.py tests/test_rls.py` → `13 passed in 3.50s`. All DB claims in the new text checked against code: true. |
| 6 | Performance | N/A | No application code changed. No measurement taken, so no numbers. |
| 7 | Code quality | PASS (4 should-fix) | Scope OK, no scope creep. `check_phases.py` OK, `git diff --check` clean, §9 table matches SKILL §1. Lint, format, typecheck, shellcheck: NOT AVAILABLE. |
| 8 | Integration | PASS (2026-12-09, after the owner set HK_APP_PASSWORD) | `sg docker -c "scripts/check.sh --build"` → 4 images `Built`, `-- build: PASS`, `ALL RUN CHECKS PASSED`, exit 0. `make up` exit 0: db healthy, migrate `Exited (0)`, api, worker, web running. `curl /api/v1/health` → 200 `{"status":"ok"}`; web :5173 → 200; api DB login = `hk_app`, not superuser or BYPASSRLS; 0 error lines in api/worker logs. (Earlier run on 2026-12-08: FAIL, HK_APP_PASSWORD missing.) |
| – | UI / accessibility | N/A | No screen changed. |

## E. Automated test table

| Command | Before | After |
|---|---|---|
| `sg docker -c "make check"` | phase files OK, 37 passed, exit 0 | phase files OK, 37 passed, 0 failed, 0 skipped, exit 0 |
| `uv run pytest -q tests/test_migrations.py tests/test_rls.py` | not run separately | 13 passed |
| `python3 scripts/check_phases.py` | OK | OK |
| `scripts/check.sh --build` | not run | 2026-12-08: FAIL (HK_APP_PASSWORD missing); 2026-12-09: 37 passed, build PASS, exit 0 |
| Lint / format / typecheck / frontend | NOT AVAILABLE | NOT AVAILABLE |

## F. Security findings

All "note" severity, none blocking:

1. .claude/agents/database-reviewer.md:22, ui-accessibility-reviewer.md:22: "never write" does not say "including through Bash" (qa-verifier and senior-qa-tester do). Fix: add it.
2. .claude/agents/error-investigator.md:21: no ban on writing other files through Bash or on destructive git commands in the file itself. Fix: add one line.
3. .claude/agents/qa-verifier.md:16, SKILL.md:42: `make up` may run `cp .env.example .env` (Makefile:5). Fix: say this is allowed, or ask the owner first.
4. web/.dockerignore:1 (old file, not in this change): no `.env` line. No leak today. Fix later.

## G. Regression report

Baseline: 37 passed, exit 0. Now: 37 passed, exit 0. No regression.

## H. Git change report

- Branch `qa-army-setup`, HEAD 54f7d82, nothing committed.
- `git diff --stat`: 10 files changed, 87 insertions(+), 7 deletions(-), plus 7 untracked items (5 agents, `.claude/skills/qa-army/`, `scripts/check.sh`) and this report.
- `git diff --check`: no output, exit 0. Untracked files checked by hand: no trailing spaces.

## I. Outstanding issues

Should fix (text only): all 6 FIXED on 2026-12-08 after the owner said "yes" (see "Fixes" below).

Small / owner decisions:

7. check.sh ignores unknown arguments (a typo like `--Build` silently skips the build).
8. D-013 does not say where non-phase work (like this branch) goes.
9. docs/MASTER_PROMPT.md:41 still says "commit after every task"; D-012 wins, but CLAUDE.md does not say decisions beat MASTER_PROMPT.
10. docs/investigations/ does not exist yet (made on first use).
11. ~~Owner must set HK_APP_PASSWORD in .env~~ Done 2026-12-09; team 8 now PASS.

## J. Final recommendation

**READY FOR APPROVAL** (2026-12-09): all 6 text fixes done, all 8 teams PASS or N/A with evidence, build and live run pass. Waiting for the owner to approve the commit (D-012). Items 7–10 and the notes in F are optional owner decisions.

---

**WHAT:** QA Army setup checked by 5 independent agents.
**WHY:** The owner asked to "release the QA Army" on the setup.
**HOW:** Real commands, fake tools for failure tests, line-by-line review of the diff.
**FILES:** 10 modified, 7 new, plus this report. No app code.
**TESTING:** 37/37 tests pass, 13/13 DB tests pass, check.sh never gives a false PASS.
**RESULT:** The setup works, the 6 text fixes are done, and the build and live app pass. Ready for the owner's approval.

## Fixes after the owner's "yes" (2026-12-08)

| # | Fix | Files |
|---|---|---|
| 1 | Error shape: API_SPEC §2 → §1.1 | .claude/skills/qa-army/SKILL.md, .claude/agents/senior-qa-tester.md, docs/ARCHITECTURE.md §9 |
| 2 | check.sh comment now says `scripts/check.sh --build` | scripts/check.sh:3 |
| 3 | Buttons at least 48×48 dp (UI_SPEC); unsourced "360 px" removed, reflow now cites WCAG 1.4.10 | .claude/agents/ui-accessibility-reviewer.md |
| 4 | Mission, owns, skills used, done when, "read docs/PROJECT_PLAN.md first", Simple Report section | the 5 new agents |
| 5 | Build "needs HK_APP_PASSWORD in .env" | SKILL.md §2, docs/ARCHITECTURE.md §8, scripts/check.sh:3 |
| 6 | Session-log entry. No PROGRESS row: scripts/check_phases.py allows only plan task IDs (P<n>-T<nn>) there | logs/phase-1/2026-12-08-session.md |

Checks after the fixes: `bash -n scripts/check.sh` OK; `python3 scripts/check_phases.py` OK; `sg docker -c "make check"` → `37 passed in 8.99s`, `ALL RUN CHECKS PASSED`, exit 0; `git diff --check` exit 0; no trailing spaces in the new files. Still open: items 7–11 above (owner decisions / small), and the optional security notes in F.
