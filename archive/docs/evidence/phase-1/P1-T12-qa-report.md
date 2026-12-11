# QA report — P1-T12, P1-T13, P1-T14 (browser tests and test report)

Date: 2026-12-10. Branch: phase-1. Nothing committed or pushed (D-012, owner asked to wait).
Test results: [TEST_REPORT.md](TEST_REPORT.md).

## A. What changed

- Playwright project: `playwright.config.ts` (desktop + phone, no retries, trace/screenshot/video off, run files in RAM), `package.json`, `package-lock.json`.
- `tests/e2e/stack.ts`: own throwaway app + database per run, real seed, logins in memory only, everything deleted at the end (D-017).
- `tests/e2e/seed.spec.ts`: 9 tests × 2 screen sizes = 18 (each role logs in and out, PIN-reset rule per role, hotel wall, hotel B cannot reset a hotel A PIN, wrong password/PIN, axe on every screen).
- `tests/e2e/compose.e2e.yml`: port 5174; Docker log off for the seed step.
- `Makefile`: `make e2e` (one run at a time). `scripts/check.sh`, `.gitignore`, `docs/TEST_PLAN.md`: small lines for e2e.
- P1-T13: Playwright helper agents (`.claude/agents/playwright-test-*.md`, `.mcp.json`, `specs/README.md`); the healer has project rules on top (ISS-022).
- 12 screenshots `P1-T12-*.png`; `TEST_REPORT.md`; ISSUES ISS-014 (wording), ISS-024 (new).

## B. Risk level

Major (new dev dependency, login tests, test data safety). Research and plan were done before building (earlier sessions).

## C. Teams

| Team | Result |
|---|---|
| qa-verifier | PASS (on the 16-test version): `make e2e` twice 16 passed, 0 leftovers, `make check` 50 passed, mutation caught |
| security-reviewer | BLOCKED on B1 (typed logins in failure files) → fixed and re-proved (ISS-024). S1, N1 fixed. S2, S3 are owner choices |
| senior-qa-tester, lead-reviewer, ui-accessibility-reviewer | Run in the earlier session; their fixes are in (WCAG 2.2 rules, focus checks, axe on PIN pad and error screens, PIN length check, screenshots only on request, empty-seed guard, error codes checked) |
| database-reviewer | N/A (no database change) |
| error-investigator | Not needed (no unexplained failure) |
| Main session re-check 2026-12-10 | 18 passed (32.8s); 18 passed with screenshots (33.2s); `make check` 50 passed; mutation: 8 failed as expected; leak test: secret not on disk |

## D. Review notes fixed

- B1 / ISS-024: the reviewer's suggested switch (`PLAYWRIGHT_NO_COPY_PROMPT`) did not stop the leak; I proved it with a failing test. Real fix: run files in RAM, deleted at the end.
- S1: `.mcp.json` uses `npx --no-install` (no surprise downloads).
- N1: Docker log off for the seed step, so the printed logins are not kept.
- Tests fail loudly if the seed logins are missing (could otherwise pass while testing nothing).

## E. Automated test table

| Check | Command | Result |
|---|---|---|
| Browser tests | `make e2e` | 18 passed, 0 failed, 0 skipped, 0 retries |
| Browser tests + screenshots | `HK_E2E_EVIDENCE=1 make e2e` | 18 passed, 12 PNGs |
| Mutation (PIN reset says 403 not 404) | `make e2e` on the scratch copy | 8 failed (expected), code put back |
| Leak test (fails on purpose after typing a fake secret) | `npx playwright test leak.spec.ts` (throwaway file) | secret in 0 disk files; RAM folder empty after |
| Backend + phase files + build | `make check` | 50 passed, ALL RUN CHECKS PASSED |
| Phase files | `python3 scripts/check_phases.py` | OK |
| Leftovers | `docker ps -a --filter name=hk-e2e` | 0 containers, 0 volumes |

All runs used a copy of the code from the git index, without the unapproved ISS-021 changes.

## F. Not tested

320 px screen, measured 48×48 buttons, keyboard-only use, PIN lock and wrong PIN length in the browser, bad hotel link, refresh keeps login, server-side session end after log out, real phones over HTTPS (ISS-010), offline (later phases). Browser tests are not in CI (ISS-023).

## G. Security findings

- Fixed: ISS-024 (high), S1, N1.
- Owner choices: S2 — block the planner's "run any code in the browser" tool; S3 — keep the planner/generator/healer agents in the repo or not.
- Notes: S4 — helper agents only on port 5174, check every test they write; N2 — use `make e2e`, a direct `npx playwright test` skips the one-at-a-time lock; N3 — a failed PIN key tap can show one digit in the error; N4 — never run with `--trace on`.

## H. Accessibility note

axe (WCAG 2.0/2.1/2.2 A and AA) on login, name list, PIN pad, error screens, hotel B list and all 6 role screens, desktop and phone: 0 serious or critical. Focus moves to the "Hello, name" heading after login.

## I. Outstanding issues

ISS-019, ISS-020, ISS-021 (waits for owner review), ISS-022 (TP-P4 open), ISS-023.

## J. Git change report

`git diff --check`: clean. ISS-021 files (`db/__init__.py`, `db/migrations/env.py`, `tests/conftest.py`, `tests/test_logs.py`, `tests/test_migrations.py`) not touched this session. New files are untracked; nothing staged, committed or pushed by this task.
