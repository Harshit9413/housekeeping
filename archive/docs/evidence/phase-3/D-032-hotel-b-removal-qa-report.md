# QA report — P3-T21: Demo Hotel B removed (D-032)

Date: 2026-12-10. Risk level: Major (database seed + tests). Owner approved option C, then "go".

## A. What changed
- db/seed.py: Hotel A only; the "only part seeded" branch removed (one hotel is saved in one transaction, so a half seed cannot happen).
- tests/test_seed.py: 3 Hotel B tests removed; counts 20 → 14 logins.
- tests/e2e: stack.ts, helpers.ts expect 14 logins and 1 hotel; seed.spec.ts phone list is Hotel A only; "Hotel B manager cannot reset a Hotel A PIN" removed; unused `userId` helper removed.
- tests/test_auth.py: the API PIN-reset 404 test now also checks the other hotel's PIN still works (this check used to live only in the removed browser test).
- Docs: D-032, ARCHITECTURE, DATA_MODEL, TEST_PLAN, TRACEABILITY, PHASES, PROGRESS, phase-3.md, WORK_DIARY, session log.

## B. Kept on purpose
Hotel-wall tests that make their own throwaway second hotel (test_rls.py, test_auth.py, test_tasks_api.py and others). Old logs, reports and D-016 as history.

## C. Checks (run by me after the review fixes)
| Check | Result |
|---|---|
| `make test` | 211 passed (214 − 3 removed) |
| `make e2e` | 18 passed (20 − 2 removed), desktop + phone |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |
| Lint / format / typecheck | NOT AVAILABLE |

## D. QA teams
| Team | Agent | Result |
|---|---|---|
| Functional, regression | qa-verifier | PASS (211); found stale TRACEABILITY line → fixed |
| Security | security-reviewer | No blockers; asked for "other hotel PIN still works" check → added |
| Code quality | lead-reviewer | PASS; unused `userId` import/export → removed; TEST_PLAN duplicate note → fixed |
| Database, UI, senior QA, error | — | Not run (owner asked for speed; no schema, migration or screen change) |

## E. Open
- docs/PROGRESS.md P3-T13/T14/T15 rows and docs/evidence/phase-3/TEST_REPORT.md still say 214 / 20. They belong to the ISS-046 task (other window); to be updated at the Phase 3 gate.
- The local demo database is empty. The owner runs `make seed` once to get the new logins (Hotel A only).
- Nothing committed (D-012).
