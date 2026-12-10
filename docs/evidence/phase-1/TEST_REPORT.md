# Phase 1 test report (P1-T14)

Date: 2026-12-10 (first draft 2026-12-09). Branch: phase-1. Nothing committed yet (D-012).

## 1. What was run

All runs used a copy of the code taken from the git index (`git checkout-index -a`) plus the new browser test files. That copy does **not** include the unapproved ISS-021 changes, so these results are for the code that is waiting for review, without ISS-021. No .env file was in the copy.

| Check | Exact command | Result |
|---|---|---|
| Browser tests (Playwright 1.65.2, axe 4.14.1) | `make e2e` (= `npx playwright test`) | **18 passed, 0 failed, 0 skipped, 0 flaky, 0 retries** (32.8s; again with screenshots on: 18 passed, 33.2s) |
| Browser tests, earlier runs (before the hotel-B test was added) | `make e2e` | 16 passed (31.3s); 16 passed (29.2s) |
| Phase files, backend tests, web build | `make check` | phase files PASS; **50 passed** (pytest on real PostgreSQL 18); web build PASS |
| Lint, format, typecheck | `make check` | NOT AVAILABLE (no tools set up yet) — not counted as a pass |

Browser tests are **not** in `make check` or CI yet (see section 5).

## 2. What the 18 browser tests prove

Every test runs on two screen sizes: **desktop** (Desktop Chrome) and **phone** (Pixel 7). 9 tests × 2 = 18. The tests stop at once with a clear error if the seed logins are missing, so they can never pass by testing nothing.

| Test (tests/e2e/seed.spec.ts) | What it proves |
|---|---|
| manager, supervisor, front_desk, admin log in (email) | The login works. The right screen shows ("Hello, name", "Hotel: Demo Hotel A", the right role). |
| staff, maintenance log in (name list + PIN pad) | The phone setup link shows the hotel's name list. Tapping a name and the PIN keys logs in. |
| … each role: PIN reset rule | Manager, supervisor, admin may reset a PIN (server answers 404 "User not found." for an unknown person). Front desk, cleaner, maintenance are refused (403 FORBIDDEN). |
| … each role: log out | Log out goes back to the login screen and the server then refuses `/me` (401). |
| Hotel wall | A phone set to hotel A lists only hotel A people; hotel B only hotel B people. |
| Hotel B manager resets a hotel A PIN | Refused with 404 "User not found." (another hotel's people are "not found", never "forbidden"). Then the hotel A cleaner still logs in with the old PIN: nothing changed. |
| Wrong password, wrong PIN | Both show the error and do **not** log in (`/me` = 401). |
| Accessibility (axe) | Rules WCAG 2.0, 2.1 and 2.2 A/AA. Run on the login screen, the name list, the PIN pad, the error screens, hotel B's list and every role screen. Any serious or critical finding fails the test. 0 found. |

**A failing test does fail (mutation checks):** (1) I let a cleaner reset a PIN on purpose: the tests failed ("Expected: 404, Received: 403"). (2) I made PIN reset answer 403 instead of 404: 8 tests failed, the new hotel B test included. Both changes were in the scratch copy only and were undone.

## 3. How the test data stays safe (D-017)

- Each run starts its own stack (`hk-e2e`, port 5174) with a new, empty database, runs the real migrations and the real seed, then deletes everything (`down -v`). Checked after each run: no hk-e2e containers or volumes left.
- The running `make up` app (port 5173) and its data are never touched.
- Database and app passwords for the run are random and live only in memory.
- The seed's logins are read from its output into memory only, never written to a file.
- Playwright "trace", "screenshot on failure" and "video" are off, because they save what was typed (passwords, PINs).
- When a test fails, Playwright always writes a text copy of the page (error-context.md), typed passwords included, and has no switch to stop it (ISS-024). So all Playwright run files go to RAM (`/dev/shm/hk-e2e-results`, never on disk) and are deleted when the run ends. Proof: a test that fails on purpose after typing a fake secret; the secret was found nowhere on disk, and the folder was empty after the run.
- The seed prints the logins once; Docker's log for that step is switched off in the test stack, so the logins are not kept in Docker's log files.
- A failing PIN check prints "6 digits", never the PIN.

## 4. Screenshots

12 screenshots, one per role per screen size, retaken 2026-12-10 with `HK_E2E_EVIDENCE=1 make e2e` (a normal run saves none), in this folder:
`P1-T12-{manager,supervisor,front_desk,admin,staff,maintenance}-{desktop,phone}.png`.

## 5. Known gaps (honest)

- Browser tests are not in CI yet. CI would need the browser installed. I'll propose this to the owner; I did not change it without approval.
- Lint, format and typecheck are not set up (NOT AVAILABLE).
- ISS-021 (keep database passwords out of logs) is not in these results: it waits for owner approval. Its own new tests (3) are not counted in the 50 above.
- ISS-019, ISS-020 (small PIN and password-saving notes) are still open.
- Not tested yet: a 320 px wide screen (no side scrolling), button size 48×48 measured, keyboard-only use, PIN lock after wrong tries and wrong PIN length in the browser, a bad hotel setup link, page refresh keeps you logged in, and that the server ends the session after log out (the test checks `/me` = 401 only).
- Use `make e2e`, not `npx playwright test` by hand: only `make e2e` makes sure one run happens at a time.
- P1-T13: the Playwright helper agents (planner, generator, healer) are installed (`.claude/agents/`, `.mcp.json`) but not used yet. The healer has project rules on top (ISS-022). Rule: qa-engineer reviews every healer change, because a healer can "fix" a test by weakening it. Open owner choices: keep them in the repo or not; block their "run any code" browser tool.
- Real phones need HTTPS (ISS-010). Tests use `http://localhost`.
- Offline tests start when the offline features arrive (later phases).

## 6. QA Army

Full A–J report: [P1-T12-qa-report.md](P1-T12-qa-report.md).
