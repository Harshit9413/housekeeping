# P2-T09 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (database, migration) · Plan: docs/research/P2-T09-readiness-rules.md (owner: "1 yes, 2 yes, 3 yes", then "you build", 2026-12-10; recorded as D-024)

## A. Task summary

Readiness rules R1–R6 per hotel, built as a **simple POC**:

1. New add-only table `readiness_rule_sets` (hotel, version, rules). A new version is a new row; the newest version is the active one.
2. The database accepts only: R1, R4, R5, R6 = true; R2, R3 = true or false; no other keys (owner answer 1).
3. `check_ready(rule_set, facts)` in worker/agents/a04_readiness/rules.py: code only, no AI. It returns Ready, or Not ready plus the list of failed rules, and the rule version used. A missing or unclear fact counts as failed.
4. `active_rules(c, hotel_id)` reads the newest version for a hotel.
5. The seed gives each demo hotel version 1 with all six rules on.

Not built: gathering the facts, setting Ready, PMS write-back (P2-T13); a screen or API to change rules (PI-26); trusted-staff skips.

## B. File change table

| File | Change |
|---|---|
| db/migrations/versions/0008_readiness_rules.py | new: table, CHECKs (version ≥ 1, rules shape), UNIQUE(hotel, version), SELECT + INSERT grant only, forced hotel wall; downgrade |
| db/models.py | `RULES_SQL`, `ReadinessRuleSet` |
| db/seed.py | v1, all rules on, per hotel |
| worker/agents/\_\_init\_\_.py, worker/agents/a04_readiness/\_\_init\_\_.py | new, empty |
| worker/agents/a04_readiness/rules.py | new: `RULES`, `ALWAYS_ON`, `check_ready`, `active_rules` |
| tests/test_readiness_rules.py | new: 36 tests |
| tests/test_rls.py, tests/test_migrations.py, tests/test_seed.py | new table in the table lists; A cannot add B's rules; seed check |
| docs/DATA_MODEL.md, docs/ROOM_STATES.md, docs/DECISIONS.md (D-024), docs/ISSUES.md (ISS-030, ISS-031) | "built in P2-T09" notes |

## C. Functionality protection

Nothing removed or renamed. A new table only; old tables are not changed. All old tests still pass.

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS (each rule failing alone → Not ready with that rule named; all pass → Ready) |
| 2 | Regression | qa-verifier | PASS (102 at a824ad8 → 136, 0 old tests removed; 139 after fixes) |
| 3 | Security | security-reviewer | PASS; 1 finding (F3) fixed, others are notes (ISS-031) |
| 4 | Exploratory / API | senior-qa-tester | GO (22 bad-input probes, all fail safe = Not ready or refused); API: N/A (no endpoint) |
| 5 | Database | database-reviewer | FAIL on F-1 → **fixed**; F-2 = old demo DB has no rules (ISS-030) |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | PASS with fixes → fixed; lint, format, typecheck NOT AVAILABLE |
| 8 | Integration | qa-verifier | PASS: one head `0008`; down to 0007 and back up; **0 model drift**; both rule-check texts identical |
| — | Performance | — | N/A (one small read per check) |
| — | Errors | error-investigator | N/A (no unexplained failure; F-1 was found by review and shown by a red test) |

**Fixed after QA (tests first):**
1. **Database F-1 / senior F1 (real bug):** a rule set with R2 or R3 left out was accepted, because in PostgreSQL a CHECK on a missing key gives NULL, and NULL passes. Red: 2 new tests failed (2 failed, 34 passed). Fix: `rules ?& ARRAY['R2','R3']` (both keys must be there) in the migration and in db/models.py. Green: 65 passed in the 4 related files.
2. **Security F3:** new test: hotel A cannot add a rule set for hotel B (refused by the hotel wall).
3. **Senior note:** new test case: the app cannot TRUNCATE (empty) the table.
4. **Lead S1, S2, N1–N3:** ROOM_STATES §5 note, D-024, DATA_MODEL wording, seed count check now includes rule sets.

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make check"` | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE; build skipped, no Docker change) |
| `sg docker -c "uv run pytest -q"` | **139 passed**, 0 failed, 0 skipped |
| `sg docker -c "uv run pytest -q tests/test_readiness_rules.py"` | 36 passed |
| migrations 0008 → 0007 → 0008 (qa-verifier) | PASS |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |

## F. Security findings

- Forced hotel wall: a hotel sees and adds only its own rule sets (tested both ways).
- The app can only read and add rule sets; UPDATE, DELETE and TRUNCATE are refused (tested), so old versions cannot be rewritten (safety rule 4).
- R1, R4, R5, R6 can never be switched off: the database refuses it, and the code checks them even if stored as off (safety rule 3).
- No AI in the rule check (safety rule 1). No secrets or guest data in the new code or tests.
- Notes for later (ISS-031): huge version number; the future rules screen needs role, reason and audit_log; P2-T13 must treat any error as Not ready.

## G. Regression

Before (commit a824ad8): 102 passed. After: 139 passed (+36 readiness tests, +1 seed test; the hotel-wall and migration tests now also cover the new table). No old test removed or weakened.

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `git diff --check` clean. Not touched: `docs/agentic/`, `docs/research/P2-T10-T13-orchestrator-agents.md` and the other session's tracking lines.

## I. Outstanding items (none block)

- ISS-030: a local demo database seeded before today has no rule set, so nothing there can be Ready (fails safe). Fix: reset and seed again — needs the owner's yes.
- ISS-031: notes for P2-T13 and PI-26 (see F).
- The plan calls the function `check_ready(rules, facts)`; the code takes the whole rule set (version + rules) so the version travels with the answer. Same behaviour.
- PI-17 (what R6 restock means) is still open; it does not change this code.

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** one table, one small rule check, 36 tests, seed rules.
- **WHY:** a room is Ready only when every fixed rule for that hotel passes (safety rule 3), with the rule version kept (rule 4).
- **HOW:** plain Postgres (CHECK, add-only grant, hotel wall) + a 30-line Python check.
- **RESULT:** the owner's 3 answers work and are tested; nothing extra built.
