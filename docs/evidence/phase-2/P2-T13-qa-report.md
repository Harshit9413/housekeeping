# P2-T13 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (the only code that sets a room Ready, safety rule 3) · Plan: docs/research/P2-T10-T13-orchestrator-agents.md (P2-T13) + D-025 (owner: "go")

## A. Task summary

Agent #4 Room Readiness, built as a **simple POC** (code only, no AI):

1. The Orchestrator runs #4 last, after `cleaning_done` and after `inspection_passed`.
2. #4 reads the room's events and counts only:
   - events after the room's newest checkout;
   - the newest `cleaning_done`;
   - an inspection that is newer than that cleaning.

   A Fail clears the earlier cleaning, so the cleaner must Finish again (D-025).
3. Facts:
   - R1: the checklist is ticked.
   - R2: not gathered (photos are LATER), so R2 is off in rule-set version 2.
   - R3: the inspection passed.
   - R4: no `repair_requested` without a later `repair_done`.
   - R5: the room is not out_of_order / out_of_service.
   - R6: the restock is ticked.
4. #4 checks the facts against the hotel's newest rule set (P2-T09). The result is one of two:
   - **Ready:** #4 sets the task to `ready` under the database guard (migration 0009) and sends `room_ready` once, with key task + rule-set version.
   - **Not ready:** the task gets `not_ready`, and the failed rules are logged in agent_runs.
5. If there is no open task, or no rule set, #4 marks the run `needs_review`.
6. ISS-033 item 1: a new checkout on a `not_ready` task puts it back to `pending` with no cleaner (in #2), so #1 sends someone again.
7. The seed adds rule-set version 2 (R2 off) for both demo hotels. Version 1 is unchanged.

## B. File change table

| File | Change |
|---|---|
| worker/agents/a04_readiness/agent.py | new: `run()` |
| worker/orchestrator.py | #4 is last in the `cleaning_done` and `inspection_passed` routes |
| worker/agents/a02_priority.py | a new checkout resets `not_ready` → `pending` and the cleaner to empty (ISS-033) |
| db/events.py | `add_event` saves a `room_id` in one text form; a bad id is refused (QA F-1) |
| db/seed.py | rule-set version 2 with R2 off |
| tests/test_readiness.py | new: 13 tests, including the plan's `test_ready_twice_same_event_once` |
| tests/test_seed.py | expects versions 1 and 2 |
| docs/ISSUES.md | ISS-033 item 1 handled; ISS-030 note; new ISS-035 |

## C. Functionality protection

Nothing was removed, renamed or weakened. The one renamed test was my own new, uncommitted test; it was renamed to match the plan's name. The guards from 0009 and 0010 are unchanged. No migration.

## D. QA Army

| Team | Agent | Result | Evidence |
|---|---|---|---|
| 1 Functional | qa-verifier, senior-qa-tester | PASS / NO-GO → fixed | Verifier: 61 passed in 5 files. 3 of 4 mutation checks caught. The 4th gap (cleaner not cleared) now has a test. Tester: F-1 (room id in capitals missed), F-3 (Fail then Pass) |
| 2 Regression | qa-verifier | PASS | 190 passed before fixes; 194 after |
| 3 Security | security-reviewer | PASS with notes | Only #4 sets `app.agent`, and it does not leak (5 pooled transactions). Hotel wall holds. No SQL injection. `"true"`/`1` are not true. No AI or guest data |
| 4 API | senior-qa-tester | N/A | no endpoint |
| 5 Database | database-reviewer | PASS | migrations up/down/up OK; notes in ISS-035 |
| 6 Performance | senior-qa-tester | PASS (POC) | the events scan has no index (ISS-035) |
| 7 Code quality | lead-reviewer | BLOCKED → fixed | B1: a Pass after a Fail, with no new cleaning, gave Ready. Re-verify: see below |
| 8 Integration | qa-verifier | PASS | checkout → #2 → #1 → cleaning_done → #4 → inspection_passed → #4 → Ready |
| UI | ui-accessibility-reviewer | N/A | no screen |
| Errors | error-investigator | N/A | the reviewers found and proved both bugs |

Fixes after QA, tests first. Both new tests failed on the old code ("2 failed, 9 passed") and pass on the fix:
- **B1 / F-3:** `inspection_failed` now clears the cleaning and the inspection, like a checkout does. Test: `test_fail_then_pass_without_new_cleaning_is_not_ready`.
- **F-1:** `add_event` saves `room_id` as a standard UUID text, so #4's text match finds every event. Test: `test_room_id_in_capitals_is_the_same_room`.
- **Verifier gap 1:** test `test_second_checkout_clears_the_cleaner`. I broke the line on purpose and the test failed, then restored the line.
- **Security L3:** test `test_other_hotel_event_naming_my_room_does_not_count`.

Lead re-verify of B1 and F-1: **PASS** (lead-reviewer ran `tests/test_readiness.py` 13 passed and the full run 194 passed; checked every add_event caller; no new issues)

## E. Automated tests

- `sg docker -c "uv run pytest -q tests/test_readiness.py"`: 13 passed.
- `sg docker -c "make check"`: ALL RUN CHECKS PASSED, **194 passed**.
- Lint, format and typecheck: NOT AVAILABLE (no ruff or pyright set up).

## F. Security findings

None block. Kept in ISS-035 for the tasks that add endpoints:
- **M1:** #4 trusts `checklist_ok` / `restock_ok` in the event. The future endpoints must check the role and set these values on the server.
- **M2:** `hk_app` can add a rule set. The settings endpoint must be manager-only and audited.
- **L1:** events are ordered by `created_at` (transaction start). Ordering by the uuidv7 id would be safer if two writers overlap.
- **L2:** the run log keeps the result, not the facts.

## G. Regression

Full suite: 194 passed (190 before the fix round, 181 before P2-T13).

## H. Git change report

- Branch: phase-2. The P2-T12 files are also still uncommitted.
- P2-T13 changed: worker/orchestrator.py, worker/agents/a02_priority.py, db/events.py, db/seed.py, tests/test_priority.py, tests/test_seed.py, and the tracking docs.
- P2-T13 new files: worker/agents/a04_readiness/agent.py, tests/test_readiness.py, and this report.
- `git diff --check` is clean. Not committed (D-012).
- Not touched: `docs/agentic/` and `docs/research/nextjs-migration.md` (other sessions).
- The session log has blank-line changes I did not make; I left them as they are.

## I. Outstanding items (none block), in ISS-035

1. **Owner question (F-2):** a task that is already Ready stays Ready after a later `inspection_failed` or `repair_requested`. #4 does not run again, and #1 logs "no open task".
2. **Owner question (F-3):** a Pass after a Fail now needs a new cleaning first. Is a Pass that overrules a Fail an "inspection override" that needs a person's approval (safety rule 2, PI-07)?
3. F-4: an inspection while a task is assigned sets it to `not_ready`, and the cleaner keeps it.
4. After `repair_done`, #4 does not run again (no route), so the room waits for the next inspection.
5. A database seeded before P2-T13 has only version 1 (R2 on), so it is never Ready (ISS-030). Reset only with the owner's yes.
6. Later:
   - an index for the events scan;
   - `room_ready` has no PMS condition (the PMS is LATER);
   - no audit_log row (same as #1 and #2);
   - the tester's untested edge cases p01, p04, p06/p07, p10, p14, p17, p18.

## J. Final recommendation

READY FOR OWNER REVIEW (lead re-verify passed). P2-T14 not started; it needs its own "go".
