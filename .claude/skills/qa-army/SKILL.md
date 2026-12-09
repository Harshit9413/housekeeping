---
name: qa-army
description: The QA Army for this housekeeping project — 8 independent check teams, the test order with this project's real commands, the risk levels, the error record and the A–J final report. Use this after EVERY implementation (start it on your own, without being asked), before saying any task is done, and whenever you review, verify or report on a change.
---

# QA Army

Rules: CLAUDE.md, section "QA Army and safety rules". QA checks the developer's work on its own and never trusts what the developer says. Every result needs evidence: the real command and its real output. Never fake output. If something could not be run, say so plainly.

## 0. Before the change: take a baseline

Run `make check` (this terminal may need `sg docker -c "make check"`) and save the counts. The regression team compares against this.

## 1. The 8 teams

| # | Team | What it checks | Who does it |
|---|------|----------------|-------------|
| 1 | Functional | Does it do what the task asked? Acceptance criteria in docs/phases/phase-N.md and docs/TEST_PLAN.md | qa-verifier, senior-qa-tester |
| 2 | Regression | Did anything that worked before break? Baseline run vs now | qa-verifier |
| 3 | Security | Login, roles, hotel walls (RLS), IDOR (opening another hotel's row by id), injection, secrets, input checks, logs | security-reviewer |
| 4 | API | Status codes, error shape (API_SPEC §1.1: code, message, details, request_id), validation, match with docs/API_SPEC.md and the app's OpenAPI | senior-qa-tester |
| 5 | Database | Migrations up/down/up, constraints, hotel wall on every hotel table, data-loss risk, indexes, N+1 queries | database-reviewer |
| 6 | Performance | Obvious slow paths. Never give a number without a real measurement | senior-qa-tester |
| 7 | Code quality | Lint, format, typecheck, dead code, scope creep, removed functionality, project rules | lead-reviewer |
| 8 | Integration | The parts work together (api + worker + db + web) and the build passes | qa-verifier |

UI changes add ui-accessibility-reviewer. Errors go to error-investigator.
Each team marks **PASS / FAIL / BLOCKED / N/A** with evidence. N/A needs a reason ("no API change in this task").

## 2. Test order and the real commands

| Step | Command | Status today |
|------|---------|--------------|
| Unit + integration + regression | `uv run pytest -q` (real PostgreSQL in Docker) | available |
| Migrations up/down/up | inside pytest: tests/test_migrations.py | available |
| Full suite | `make check` (phase files + pytest) | available |
| Frontend (if touched) | none: web/package.json has only `dev` | NOT AVAILABLE |
| Lint | none | NOT AVAILABLE |
| Format check | none | NOT AVAILABLE |
| Typecheck | none | NOT AVAILABLE |
| Build | `scripts/check.sh --build` (= `docker compose build`) | available, slow (needs HK_APP_PASSWORD in .env) |
| Live run | `make up`, then `curl -s http://127.0.0.1:8000/api/v1/health` | available (needs HK_APP_PASSWORD in .env) |

Never install a missing tool without the owner's yes. Give the exact install command instead.

## 3. Error record (docs/ISSUES.md, long ones in docs/investigations/)

ID, severity (blocker = CRITICAL / high / medium / low / info), file:line, function, message (secrets → [REDACTED]), how to reproduce, root cause, impact, fix, regression test, verification.

## 4. Final report A–J (every task)

In the chat: the project's Simple Report (CLAUDE.md, under 200 words) plus a link to the full report. Save the full report in docs/evidence/phase-N/<task-id>-qa-report.md (D-014). Full report:

- **A. Task summary**
- **B. File change table** — file | created/modified | why. If nothing was removed, write exactly: "No existing files or functionality were removed."
- **C. Functionality protection** — which existing behaviour you checked is still intact, and how
- **D. QA Army table** — 8 teams × PASS/FAIL/BLOCKED/N/A + evidence
- **E. Automated test table** — exact commands, real pass/fail/skip counts, before and after
- **F. Security findings** — severity, file:line, fix (or "none found", with what was checked)
- **G. Regression report** — baseline vs now
- **H. Git change report** — `git status`, `git diff --stat`, `git diff --check` output
- **I. Outstanding issues**
- **J. Final recommendation** — exactly ONE of: READY FOR REVIEW / READY FOR APPROVAL / BLOCKED — ACTION REQUIRED / NOT SAFE TO MERGE

End with a short simple-English summary: WHAT / WHY / HOW / FILES / TESTING / RESULT.
