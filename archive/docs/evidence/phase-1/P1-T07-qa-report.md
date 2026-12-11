# QA report: P1-T07 seed script with 2 hotels (branch phase-1, not committed)

Date: 2026-12-09. Risk level: **Major** (database, migration, new table). Checked by 5 QA teams. All of them were read-only. No secrets appear in this report: printed logins were redacted ([REDACTED]) in every run.

## A. Task summary

`make seed` adds fake demo data for 2 hotels (D-006 X3, D-016):

- **Demo Hotel A:** 50 rooms on 3 floors (17 / 17 / 16, PI-14), with 8 cleaners, 2 maintenance, 1 supervisor, 1 front desk, 1 manager and 1 admin.
- **Demo Hotel B:** 5 rooms (101–105), with 1 person per role.

There is a new `rooms` table (migration 0003):

- The hotel walls (row-level security, forced) are on.
- The app role `hk_app` can read, add and change rooms, but cannot delete them.
- A room number cannot be blank and cannot start or end with a space.

How the seed behaves:

- Logins are made at random and printed once. Only Argon2id hashes are stored.
- A second run changes nothing and says so.
- If only part of the data is there, the seed stops and changes nothing.

## B. File change table

| File | Created / modified | Why |
|---|---|---|
| db/migrations/versions/0003_rooms.py | created | rooms table, hotel_wall policy, rights for hk_app (no DELETE), CHECKs |
| db/models.py | modified | Room model with the same rules as the migration |
| db/seed.py | created | The seed: 2 hotels, roles, people, rooms, random logins printed once |
| Makefile | modified | `seed` rebuilds the image and runs `alembic upgrade head` first |
| tests/test_seed.py | created | Counts, floors, run-twice, half-seeded refusal, every printed login works, hasher settings match |
| tests/test_migrations.py | modified | rooms constraints (unique number per hotel, version ≥ 1, no blank or edge-space number) |
| tests/test_rls.py | modified | rooms in the wall tests (read, insert, move to other hotel, no delete) |
| docs/DECISIONS.md | modified | D-016 |
| docs/PLAN_ISSUES.md | modified | PI-14 accepted; new PI-27, PI-28 |
| docs/DATA_MODEL.md, docs/TEST_PLAN.md, docs/TRACEABILITY.md | modified | rooms table, rights, tests, trace rows |
| CLAUDE.md | modified | `make seed` line (other lines in the file were changed by another session, not this task) |
| docs/PROGRESS.md, docs/phases/phase-1.md, docs/WORK_DIARY.md, logs/phase-1/2026-12-09-session.md | modified | Tracking |
| docs/evidence/phase-1/P1-T07-qa-report.md | created | This report (D-014) |

No existing files or functionality were removed. The Makefile `seed` line was replaced. Before, it only printed "not built yet"; now it runs the seed.

## C. Functionality protection

- All 37 tests from the baseline (a69d350) still pass: login, PIN lock, the hotel walls on the 6 old tables, logs, health and migrations.
- `alembic upgrade head`, then downgrade, then upgrade again works on a clean database (test_migrations).
- The app still logs in as `hk_app`, which is not the owner. Rooms are forced under RLS too (test_rls).
- Every printed login works through the real login API, with the right role and hotel (test_seed).

## D. QA Army table

| Team | Agent | Result | Evidence |
|---|---|---|---|
| 1 Functional | qa-verifier | PASS | 50 passed; `make check` green |
| 2 Regression | qa-verifier | PASS | 37 → 50, none lost |
| 3 Security | security-reviewer | PASS (cleared) | N1 CI/screenshot note, N3 hide_parameters, N5 hasher test: all fixed |
| 4 Database | database-reviewer | PASS | L2 (pms_room_ref unique) moved to PI-28 for Phase 2 |
| 5 Exploratory / API | senior-qa-tester | GO | M1, M2, L1–L4 fixed (edge-space numbers, half-seeded refusal, all logins tested) |
| 6 UI / accessibility | ui-accessibility-reviewer | N/A | No screens changed |
| 7 Code quality | lead-reviewer | PASS with fixes (fixed) | S2 Makefile, N2, N3, N5, N6 fixed; S1 → PI-27; S3 minor, open |
| 8 Integration | qa-verifier | PASS | Throwaway compose project: fresh DB → migrate → seed → second run "Already seeded" |

error-investigator: not needed (no failing check left).

## E. Automated test table

| Command | Before (a69d350) | After |
|---|---|---|
| `sg docker -c "uv run pytest -q"` | 37 passed, 0 failed, 0 skipped | 50 passed, 0 failed, 0 skipped |
| `sg docker -c "make check"` | all run checks passed | ALL RUN CHECKS PASSED (lint, format, typecheck: NOT AVAILABLE; build: SKIPPED) |
| `python3 scripts/check_phases.py` | OK | OK |
| `COMPOSE_PROJECT_NAME=hkseedcheck make seed` (twice, then `docker compose down -v`) | target not built | 1st run: data added, 20 logins printed ([REDACTED]); 2nd run: "Already seeded. Nothing changed." |

## F. Security findings

The security-reviewer found nothing blocking. It checked:

- **Hotel walls:** RLS is forced on rooms. hk_app has no DELETE and no BYPASSRLS. An insert or move into another hotel is refused (tested).
- **Secrets:** no password or PIN is in code, git or logs. Only hashes are stored. Logins are printed once, with a warning: no screenshots, and never in CI (automatic build checks). Errors carry no values (`hide_parameters`).
- **Fake data only:** emails end in `@example.test` (tested). No real names.
- **Hasher:** the Argon2 settings match api/auth.py (tested).

## G. Regression report

Baseline a69d350: 37 passed. Now: 50 passed. Nothing was lost. 13 new tests (rooms constraints, rooms walls, seed).

## H. Git change report

`git status --short`:
```
 M .claude/skills/logging-and-progress/SKILL.md   (another session; not touched by this task)
 M CLAUDE.md
 M Makefile
 M db/models.py
 M docs/DATA_MODEL.md
 M docs/DECISIONS.md
 M docs/PLAN_ISSUES.md
 M docs/PROGRESS.md
 M docs/TEST_PLAN.md
 M docs/TRACEABILITY.md
 M docs/phases/phase-1.md
 M tests/test_migrations.py
 M tests/test_rls.py
?? db/migrations/versions/0003_rooms.py
?? db/seed.py
?? docs/WORK_DIARY.md
?? logs/phase-1/2026-12-09-session.md
?? tests/test_seed.py
```

`git diff --stat`: 13 files changed, 102 insertions(+), 19 deletions(-). Untracked new files are not counted.
`git diff --check`: clean (no output).

## I. Outstanding issues

- **PI-27 (owner decision, before P1-T12):** how Playwright gets the role logins, since they are random and printed once.
- **PI-28 (Phase 2):** add UNIQUE(hotel_id, pms_room_ref).
- **Owner OK needed on D-016's "Also" items**, mainly: rooms cannot be deleted by the app.
- **lead-reviewer S3 (minor):** `login` is set in two branches of `seed()`. It works and has a comment, and could be tidied later.
- **pr-review-toolkit** is not installed (P0-T01). Install it with `/plugin install pr-review-toolkit@claude-plugins-official`.
- **The owner's local database** is at migration 0002. The next `make seed` runs 0003 first.

## J. Final recommendation

**READY FOR APPROVAL**

---

- **WHAT:** fake demo data for 2 hotels, plus a rooms table.
- **WHY:** so every role can log in and try the app, and so we can prove hotel A never sees hotel B.
- **HOW:** a migration for rooms with hotel walls, a one-time seed script, and random logins shown once.
- **FILES:** see B.
- **TESTING:** 50 tests on real PostgreSQL, `make check`, and a throwaway `make seed` run twice.
- **RESULT:** works, and is not committed (D-012).
