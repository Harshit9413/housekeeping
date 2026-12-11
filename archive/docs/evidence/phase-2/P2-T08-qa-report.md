# P2-T08 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (database, migration) · Plan: docs/research/P2-T08-room-states.md (approved by owner 2026-12-10: "2.3 Room states and rules  ok you continue on this and not make this more complex his")

## A. Task summary

Room states, built as a **simple POC**:

1. `rooms` gets occupancy (from the PMS), condition (ours) and 6 flags: dnd, refused_service, make_up_room, late_checkout, early_arrival, vip. CHECK rules allow only the values in docs/ROOM_STATES.md. "Ready" is not a condition: only agent #4 decides it (P2-T09/P2-T13).
2. New add-only table `room_status_history`: from/to condition, from/to occupancy, who (type + id), reason, event.
3. `change_room()` in db/rooms.py changes the room and writes one history row **in the same step**; `version` goes up by 1.
4. Hotel wall forced on the history; it can only point at a room and event of the same hotel; the app can only read and add history rows.

Not built: `board_state` (waits for P2-T10..T13, PI-01); who may set which value (P2-T10/P2-T13).

## B. File change table

| File | Change |
|---|---|
| db/migrations/versions/0007_room_states.py | new: room columns + CHECKs; room_status_history, same-hotel FKs, CHECKs, SELECT + INSERT grant only, forced hotel wall; downgrade |
| db/models.py | OCCUPANCY, CONDITION values; Room columns and CHECKs; `RoomStatusHistory` |
| db/rooms.py | new: `change_room()` |
| tests/test_room_states.py | new: 15 tests |
| tests/test_rls.py, tests/test_migrations.py | `room_status_history` added to the table lists |
| docs/DATA_MODEL.md, docs/TRACEABILITY.md, docs/TEST_PLAN.md | "built in P2-T08" notes, file names |
| docs/ISSUES.md | ISS-028, ISS-029 (open notes) |

## C. Functionality protection

Nothing removed or renamed. New room columns have defaults, so old rooms and the seed keep working (seed tests pass).

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS |
| 2 | Regression | qa-verifier | PASS (87 → 99 before fixes, 0 old tests removed) |
| 3 | Security | security-reviewer | Cleared with fixes, no blockers; hotel wall, add-only, SQL injection, secrets: PASS (6 probes) |
| 4 | Exploratory / API | senior-qa-tester | GO (32 probes incl. two changes at once); API: N/A (no endpoint yet) |
| 5 | Database | database-reviewer | PASS with 4 minors |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | pass with fixes → fixed; lint, format, typecheck NOT AVAILABLE |
| 8 | Integration | qa-verifier | PASS: up → down → up → base → up, also with data; **0 model drift** |
| — | Performance | senior-qa-tester | PASS (note: history read by room is a full scan until an index exists, ISS-029) |
| — | Errors | error-investigator | N/A (no failure) |

**Fixed after QA (tests first):**
1. **Lead M1 / senior MINOR-3:** a flag change left no trace of which flag. Now the flag and new value go in `reason`, e.g. `DND on [dnd=True]`.
2. **Senior MINOR-2 / lead m4:** a blank "who" (`"   "`) was accepted. CHECK now uses `btrim(changed_by) <> ''`.
3. **Security m3 / lead m3:** new test: a history row cannot point at another hotel's event.
4. **Lead m5–m7:** comments (reason rule, PG18 need), clearer SQL names.
5. **Lead B0:** owner approval recorded (plan status, PROGRESS, session log).

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make check"` | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE) |
| `sg docker -c "uv run pytest -q"` | 102 passed, 0 failed, 0 skipped |
| migrations up/down/up (qa-verifier) | PASS, with data |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |

## F. Security findings

- Forced hotel wall on room_status_history; another hotel's rows are hidden and cannot be added (tested).
- App cannot UPDATE or DELETE history (tested): the trail cannot be rewritten (safety rule 4).
- Field names are checked against a fixed list before they reach SQL; values are bound parameters (no SQL injection).
- **Open (ISS-028, medium):** the app user can still run a plain UPDATE on rooms and skip the history. Today only `change_room()` writes rooms. Fix with a trigger before P2-T10/P2-T13.
- Note: `reason` is free text with no length limit; rule: short, never a guest name (ISS-029).

## G. Regression

Before (commit 2cb61e2): 87 passed. After: 102 passed (+15 room-state tests). No old test changed except adding the new table to two table lists.

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `git diff --check` clean. Not touched: `docs/agentic/` and `docs/research/P2-T09-readiness-rules.md` (other session's work).

## I. Outstanding items (none block)

- ISS-028: plain UPDATE on rooms skips history → trigger before P2-T10/T13.
- ISS-029: no per-room history index; reason length; 'yes' becomes true; role limits (P2-T10/T13); board_state (PI-01); downgrade drops history (fake data only).

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** one migration, one helper, 15 tests.
- **WHY:** every room change is saved with who, when and why (safety rule 4), ready for the readiness rules (P2-T09).
- **HOW:** plain Postgres: CHECK rules, add-only grant, same-hotel links, hotel wall, one-step write.
- **RESULT:** plan items 1–4 work and are tested; nothing extra built.
