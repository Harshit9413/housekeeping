# ISS-037 fix — MAJOR-1 and M-1 from the P2-T16 review (A–J)

Date: 2026-12-10 · Branch: phase-2 (on top of c63d514) · Risk level: Major (bug fix in the database rights and the Orchestrator) · Owner: "go head" (fix now, before the Phase 2 gate)

## A. Task summary

Two bugs found by the P2-T16 review (ISS-037) are fixed, tests first.

- **MAJOR-1:** a Pass on a room still dirty from rework set the room to Inspected. Now a Pass sets Inspected only when the room is Clean. Otherwise the room stays as it is.
- **M-1:** the app login (hk_app) could change any column of `tasks`. This means a Ready task could be moved to another room without agent #4. Now hk_app may change only the 7 columns the agents use.

## B. File change table

| File | Change |
|---|---|
| db/migrations/versions/0011_task_update_columns.py | New. Takes back full UPDATE on `tasks`, then grants UPDATE on 7 columns: status, priority, priority_reason, staff_id, assign_reason, updated_at, updated_by. The downgrade puts back the 0009 rights |
| worker/orchestrator.py | `route()`: on `inspection_passed`, the condition change is dropped unless the room is `clean` |
| tests/test_proof_flow.py | The p0 step (a Pass with no new cleaning) now also checks that the room stays `dirty` |
| tests/test_orchestrator.py | New `test_app_cannot_move_a_task_to_another_room`. It checks that room_id, hotel_id, created_at and created_by are refused, and that hk_app's UPDATE list is exactly the 7 columns |
| docs/ROOM_STATES.md, docs/AGENT_CONTRACTS.md, docs/EVENTS.md | A Pass sets Inspected only from Clean. EVENTS.md: the later PMS write-back must follow the real change in room_status_history, not the raw event |
| docs/ISSUES.md | ISS-037: MAJOR-1 and M-1 fixed. Two later items added |
| docs/PROGRESS.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md | Tracking |
| docs/evidence/phase-2/P2-ISS-037-fix-qa-report.md | New (this report) |

## C. Functionality protection

Nothing was removed or renamed. Migrations 0001–0010 are unchanged. The UPDATE rights were narrowed, and every column the agents write is still granted:

- a01: lines 29 and 54
- a02: the add-or-update query
- a04: line 60

All 203 tests pass, including every agent and proof-flow test. The F-3 path (a new Pass after a corrected Fail) still works.

## D. Tests run (real commands, real output)

| Command | Result |
|---|---|
| `sg docker -c "uv run pytest -q"` before the fix (new checks) | 2 failed as intended: "DID NOT RAISE" (M-1), and condition `inspected` instead of `dirty` (MAJOR-1) |
| `sg docker -c "make check"` after the fix | ALL RUN CHECKS PASSED, **203 passed**, 0 skipped. Lint, format and typecheck show NOT AVAILABLE |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |
| tests/test_migrations.py (inside make check) | up/down/up through 0011 passes |

## E. QA Army results

| Team | Verdict | Notes |
|---|---|---|
| qa-verifier | PASS | 203 passed, make check PASS, migration chain fine, every written column granted |
| database-reviewer | GO | Up/down/up restores the exact 0009 rights. FOR UPDATE works. RLS (hotel wall) is intact. DELETE and TRUNCATE are refused |
| lead-reviewer | GO (pass with fixes) | Put the old code back: both new checks fail on it. Checked every starting condition. Docs fix done (finding 1) |
| security-reviewer | GO, cleared | 5 own attack probes as hk_app, all held. The `ON CONFLICT … SET room_id` path is refused. Rule 3 guard holds on UPDATE and INSERT. S-1 (pin the exact 7 columns) added to the test |
| senior-qa-tester | Covered | Behaviour change is one condition branch, tested by the proof flow and lead-reviewer's walk-through |
| ui-accessibility-reviewer | N/A | No screen |
| error-investigator | N/A | No failures |

## F. Safety rules

1. **AI:** not touched.
2. **Person approves:** not touched.
3. **Only #4 sets Ready:** still holds. The ready guard (0009) is unchanged, and the task can no longer be moved to another room after Ready.
4. **Traceable:** still holds. A Pass on a dirty room now writes no false Inspected row to the room history.

## G. Risks and open items (all in ISS-037)

- hk_app can still take a Ready task out of Ready, or change its staff_id or priority, without #4. This is not a Rule 3 break, but it muddies the audit trail. Phase 3 follow-up.
- The `ON CONFLICT … SET room_id` path has no test of its own. The reviewers checked by hand that it is refused.
- Older minor items from P2-T16 stay open (ISS-037 "Minor/later").
- Owner questions Q1–Q3 (ISS-036) are still open.

## H. Git

`git status` / `git diff --stat` / `git diff --check` were run before and after the fix. 11 tracked files changed (+66 / −10) and 1 new migration was added. `docs/agentic/` and `docs/research/nextjs-migration.md` were not touched. Nothing was committed (D-012) or pushed.

## I. Evidence

This report. Session log section "ISS-037 fix (MAJOR-1, M-1)". The security reviewer's probes are in the scratchpad only, not in the repo.

## J. Verdict

**GO.** Both bugs are fixed and tested, all QA teams are GO, and nothing blocks P2-T18.
