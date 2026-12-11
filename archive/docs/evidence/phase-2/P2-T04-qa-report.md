# P2-T04 — QA report (A–J)

Date: 2026-12-10 · Branch: phase-2 · Risk level: Major (database, migration) · Decision: D-022

## A. Task summary

Standard events + outbox table, built as a **simple POC with five features only** (owner's request):

1. Events table `events_outbox` (stores events like `room.ready`, `pms.checkout`).
2. Outbox: `add_event()` saves the event inside the caller's own database step, so it is saved together with the change or not at all.
3. Duplicate protection: UNIQUE(hotel_id, idempotency_key); a repeat returns False and saves nothing.
4. Hotel wall: row-level security (ENABLE + FORCE, policy `hotel_wall`); each hotel sees only its own events.
5. Status: only `pending`, `sent`, `failed` (database check).

Not built (D-022): causation/correlation IDs, hop count, attempts, sent_at, last_error, event-name list, payload checks, the sender, retries, Kafka, the PMS link.

## B. File change table

| File | Change |
|---|---|
| db/models.py | added `EventOutbox` model |
| db/events.py | new: `add_event()` helper |
| db/migrations/versions/0004_events_outbox.py | new: table, constraints, index, grant (no DELETE), forced hotel wall |
| tests/test_events_outbox.py | new: 12 tests (written first, failed first) |
| tests/test_rls.py, tests/test_migrations.py | events_outbox added to the table lists (+ one fake row per hotel) |
| docs/DECISIONS.md | D-022 |
| docs/DATA_MODEL.md | §3.7 note: what was built |
| docs/research/P2-T04-events-outbox.md | plan v2 (approved) |
| docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md | tracking |

## C. Functionality protection

No existing code, endpoint, table, login or test was removed or changed in behaviour. Only additions. The two test-list edits make existing hotel-wall and migration tests also cover the new table.

## D. QA Army

| # | Team | Agent | Result |
|---|---|---|---|
| 1 | Functional | qa-verifier | PASS |
| 2 | Regression | qa-verifier | PASS (53 before → 65 now, 0 failed) |
| 3 | Security | security-reviewer | PASS, no blockers (3 minor notes, see I) |
| 4 | Database | database-reviewer | PASS (no model/migration drift; up/down/up OK) |
| 5 | Exploratory | senior-qa-tester | GO (9 extra scratch checks passed: no hotel set, hotel move refused, same-key race, bad status) |
| 6 | UI / accessibility | — | N/A (no screens) |
| 7 | Code quality | lead-reviewer | Pass with doc fixes (done) |
| 8 | Integration | qa-verifier | PASS |
| — | Errors | error-investigator | Not needed (no failures) |

## E. Automated tests

| Command | Result |
|---|---|
| `sg docker -c "make test"` | 65 passed, 0 failed, 0 skipped |
| `make check` | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE; docker build: SKIPPED) |
| `python3 scripts/check_phases.py` | OK |
| `git diff --check` | clean |

## F. Security findings

- Hotel wall forced on the new table; insert/read with no hotel set is refused / returns nothing.
- App login cannot DELETE events and can UPDATE only status, updated_at, updated_by (cannot move an event to another hotel).
- Payload must hold IDs only (no guest data): a code comment and review rule today, **not enforced** — fix before the first real caller.
- Minor: database check error text can include the row (payload); log only the constraint name.
- Minor: no clean-up of old events yet.

## G. Regression

Full suite before: 53 passed. After: 65 passed (12 new). No existing test changed its meaning.

## H. Git change report

Branch phase-2. Not committed, not pushed (D-012). `git diff --check` clean. `docs/agentic/` is another session's work and was not touched.

## I. Outstanding items (none block)

1. Payload-IDs-only is not enforced in code (before the first real caller).
2. Status can move from `sent` back to `pending`, and a new event can start as `sent` (feature 5 only limits the values).
3. Keys with spaces (`"k "` vs `"k"`) count as different keys; not trimmed.
4. Check error text can carry the payload into logs.
5. No status index and no clean-up of old events — add with the sender (P2-T05).
6. Three scratch checks (no-hotel insert, same-key race, hotel move) are not in the repo tests.
7. The `not_empty` check is a small extra, following the 0003 pattern.
8. pr-review-toolkit is not installed; lead-reviewer used its manual checklist.

## J. Final recommendation

**READY FOR APPROVAL**

- **WHAT:** one events table, one helper, one migration, 12 tests.
- **WHY:** every "something happened" message is saved once, in the same step as the change, inside the hotel's wall.
- **HOW:** plain SQL insert with `ON CONFLICT DO NOTHING`; database rules do the checking.
- **FILES:** see B.
- **TESTING:** see E.
- **RESULT:** all five features work and are tested; nothing extra was built.
