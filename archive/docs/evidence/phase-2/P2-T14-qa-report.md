# P2-T14 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (proof of the whole demo flow, D-025 point 8) · Spec: docs/research/P2-T10-T13-orchestrator-agents.md line 159 (owner: "go")

## A. Task summary

One new test, `tests/test_proof_flow.py::test_checkout_to_ready_with_fail_and_rework`. It runs the real chain (events → Orchestrator → agent #2 → agent #1 → agent #4 → database guards) on a throwaway PostgreSQL, with fake data only:

1. Checkout: the task gets priority 2 "departure", the room is dirty, and the task goes to cleaner "Fake A" with the reason "fewest tasks today: 0 of 8".
2. Cleaner "Fake B" joins (freer now).
3. Finish: not ready, only rule R3 failed (waits for the inspection).
4. Fail: the room is dirty and the task goes back to **Fake A**, with the reason "rework after failed inspection".
5. A Pass with no new Finish: still not ready.
6. Finish, then Pass: the task is ready, still with Fake A, the room is inspected, and exactly one `room_ready` message was sent.

No production code changed.

## B. File change table

| File | Change |
|---|---|
| tests/test_proof_flow.py | New, 45 lines. Reuses the helpers from test_readiness, test_assignment and test_orchestrator |
| docs/evidence/phase-2/P2-T14-qa-report.md | New (this report) |
| docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md | Tracking |

## C. Functionality protection

Nothing was removed, renamed or weakened. No production code, migration or endpoint changed.

## D. QA Army

| Team | Result |
|---|---|
| qa-verifier (functional, regression, integration) | PASS. 4 of 4 runs passed. `make check`: 195 passed |
| senior-qa-tester | GO with F1 (medium): "same cleaner" could not fail with one cleaner and a loose reason check. F2 and F3 (low): first reason not exact; the end did not check the cleaner. Its mutation run showed that the first version missed a broken rework rule |
| security-reviewer | PASS. Fake data only, no secrets, hotel wall not weakened, only #4 sets Ready. Cross-hotel checks live in test_rls.py (44 passed) |
| database-reviewer | PASS. Hotel-walled query, bound parameters, strict `.one()`, no migration |
| lead-reviewer | PASS with fixes: add a second cleaner; exact rework reason; `== "not_ready"` instead of `!= "ready"` |
| ui-accessibility-reviewer | N/A (no screens) |
| error-investigator | N/A (no failing check) |

All 5 findings were fixed in the test (F1 to F3 plus the lead review's 3 fixes, which overlap).

## E. Automated tests

- `sg docker -c "uv run pytest -q tests/test_proof_flow.py"`: 1 passed.
- Mutation proof (code broken on purpose, then restored, and `git diff` was clean afterwards):
  - In agent #1, `if same:` was changed to `if False:`. The test FAILS with `'rework, first cleaner off shift; …' != 'rework after failed inspection'`.
  - Before the fixes, an earlier mutation in agent #4 was also caught (`if e.event_name in ("pms.checkout",):`).
- `sg docker -c "make check"`: ALL RUN CHECKS PASSED, **195 passed** (194 before, +1), 0 failed, 0 skipped. Lint, format and typecheck: NOT AVAILABLE.

## F. Security findings

None. Fake names only ("Fake A", "Fake B"). No secrets, no guest data, no .env read.

## G. Regression

194 → 195 passed. No other test changed.

## H. Git change report

- New: `tests/test_proof_flow.py` and this report. Tracking docs edited.
- The session log's ~19 blank-line changes are not from this task and were left as they are (owner question b).
- Untouched: `docs/agentic/` and `docs/research/nextjs-migration.md` (other sessions).
- Not committed (D-012). Nothing pushed.

## I. Outstanding items (none block)

- Owner questions still open: (a) blocked rooms (ISS-034), (b) the blank lines in the session log, F-2 and F-3 (ISS-035).
- Note (database review, no change): if a second checkout happens after Ready, `look()` would fail loudly on `.one()`. This test never does that.

## J. Final recommendation

GO. The demo flow is proven end to end, and the test fails if the rework rule breaks. Next: P2-T15 (short test report), on the owner's go.
