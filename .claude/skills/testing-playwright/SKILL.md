---
name: testing-playwright
description: How tests work in this housekeeping project — Playwright in tests/e2e/ (planner, generator, healer), desktop and phone projects, role logins from seed, offline tests, axe, evidence screenshots, TEST_REPORT.md, pytest on real Postgres, AI fake mode, and "a skip is a bug". Use this whenever you write, fix, run or review any test or claim something works in this repo, even a one-line fix, because no task is done without proof.
---

# Testing (Playwright + pytest)

Full detail: **docs/TEST_PLAN.md**. Research: docs/research/G-testing.md. Done rules: MASTER_PROMPT §11.

## Where things go

| What | Where |
|---|---|
| Browser tests | `tests/e2e/` (D-006 X4; set `testDir` in the Playwright config) |
| Planner output | `specs/<flow>.md`, one file per user flow |
| Evidence screenshots | `docs/evidence/phase-N/` |
| Phase test report | `docs/evidence/phase-N/TEST_REPORT.md` |
| Backend tests | pytest, real Postgres via testcontainers 4.15.0 |

## Playwright flow

1. **Planner** writes `specs/<flow>.md`: steps, roles, expected results.
2. **Generator** writes the test in `tests/e2e/` from the spec.
3. **Healer** fixes broken locators or waits. **qa-engineer reviews every healer change.** Why: a healer can "fix" a test by weakening it.

## Rules

1. **Two projects: desktop and phone.** Every screen touched is tested at both sizes.
2. **Log in as each role** using seed test accounts. Test that each role cannot see or do what it should not.
3. **Two hotels in seed** (D-006 X3): test that hotel A never sees hotel B.
4. **Offline tests** use `context.setOffline(true)`, then back online, then check the outbox sent once.
5. **axe on every screen**: serious or critical fails the test.
6. **Save an evidence screenshot** of the key state in `docs/evidence/phase-N/`.
7. **A skip is a bug.** Any `skip`/`fixme` needs a docs/ISSUES.md ID in the reason. `make test` fails on a skip without one. Never trust a run that has skips.
8. **Flaky = fix the cause.** No blind `retries`, no longer timeouts as a fix. Use superpowers `systematic-debugging`.
9. **Wait on state, not on time.** Use web-first assertions (`expect(...).toBeVisible()`), never fixed sleeps.
10. **Fake data only.** No real guests, no real phones or emails.

## AI in tests

AI runs in **fake mode** in CI and all normal tests. Live AI only when the owner says so. No Ollama, no model speed tests (D-005).

## "Must never" tests

Every "must never" rule touched by a task gets a test (plan §5, MASTER_PROMPT §11). Examples:
- No one but #4 can set Ready.
- Front Desk cannot change a status.
- AI output cannot write a number.
- A photo row never holds image bytes.
- Hotel A cannot read hotel B.

## Backend tests

- pytest + testcontainers Postgres 18 with pgvector. No SQLite.
- PMS switchboard failures each have a test (see `pms-adapter`).
- Write the failing test first: superpowers `test-driven-development`.

## TEST_REPORT.md (per phase)

List: what was run (exact command), pass/fail counts, skips with issue IDs (should be zero), screenshots saved, known gaps. Honest numbers only.

## Before you say "tests pass"

Run `make test` (from Phase 1), read the output, and quote the counts. Use superpowers `verification-before-completion`. Then update the logs (`logging-and-progress`).
