# Phase 1 — Foundation

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

Build the base the rest stands on: folders, Docker, a small API with a health check, the first database tables, login for every role (PIN on phones), walls between hotels, fake starting data, logging, Makefile and CI.

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 1.1 | Repo, Docker and Makefile | P1-T01, P1-T02, P1-T10 | `make up` starts every service. |
| 1.2 | API and database base | P1-T03, P1-T04, P1-T08 | Health check answers; first migration runs; logs have no secrets or guest IDs. |
| 1.3 | Login and hotel walls | P1-T05, P1-T06, P1-T07 | Each role can log in; PIN locks after too many tries; RLS tests prove hotel 1 cannot see hotel 2 (TEST_PLAN §5). |
| 1.4 | Web skeleton, CI and Playwright | P1-T09, P1-T11, P1-T12, P1-T13 | Web app shows a login and an empty screen per role; CI runs `make test`; seed.spec.ts passes on desktop and phone. |
| 1.5 | Proof and close | P1-T14, P1-T15, P1-T16, P1-T17 | TEST_REPORT, code review and security review done; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P1-T01 | Repo folders (api, worker, web, tests) | devops-engineer | done | 2026-12-08 |
| P1-T02 | Docker Compose: api, worker, db (PostgreSQL 18 + pgvector), queue store (Redis or Postgres — X1 open), web | devops-engineer | done | 2026-12-08 |
| P1-T03 | FastAPI skeleton with a health check | backend-engineer | done | 2026-12-08 |
| P1-T04 | First database migrations (Alembic, plain SQLAlchemy 2 — X8) | database-engineer | done | 2026-12-08 |
| P1-T05 | Login for all 6 roles; PIN login on phones; lock after too many wrong PINs | backend-engineer | done | 2026-12-08 |
| P1-T06 | Hotel separation in the database (row-level security; app is not the table owner) | database-engineer | done | 2026-12-08 |
| P1-T07 | Seed script with 2 hotels (X3). Hotel 1: 50 rooms on 3 floors, 8 cleaners, 2 maintenance, 1 supervisor, 1 front desk, 1 manager. Size of hotel 2: Proposal — to decide | database-engineer | done | 2026-12-09 |
| P1-T08 | Structured logging (no secrets, no guest IDs) | backend-engineer | done | 2026-12-08 |
| P1-T09 | Web app skeleton (React + TS + Vite + Tailwind + i18next + PWA) with login and empty screens per role | frontend-engineer | done | 2026-12-09 |
| P1-T10 | Makefile: `make up`, `make test` | devops-engineer | done | 2026-12-08 |
| P1-T11 | CI (runs the tests on every push) | devops-engineer | review | — |
| P1-T12 | Playwright project in tests/e2e (X4), desktop + phone, seed test that logs in as each role | qa-engineer | review | docs/evidence/phase-1/P1-T12-qa-report.md |
| P1-T13 | Run init-agents (Playwright test agents) | qa-engineer | review | docs/evidence/phase-1/P1-T12-qa-report.md |
| P1-T14 | Test report in docs/evidence/phase-1/TEST_REPORT.md | qa-engineer | review | docs/evidence/phase-1/P1-T12-qa-report.md |
| P1-T15 | Code review | lead-reviewer | skipped | owner decision D-019 |
| P1-T16 | Security review | security-reviewer | skipped | owner decision D-019 |
| P1-T17 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | skipped | owner decision D-019 |

## What is finished

- P1-T01: folders api/, worker/, web/, tests/, tests/e2e/ exist (proof: `ls`); list in docs/ARCHITECTURE.md §8; TR-P1 marked built in TRACEABILITY.
- P1-T02: docker-compose.yml runs db, api, worker, web (proof: `docker compose ps` — db healthy, others running; http://127.0.0.1:8000/docs answers 200; http://127.0.0.1:5173 shows the page). No queue container (D-008).
- P1-T10: Makefile with up, down, test, seed (proof: `make up` in a clean clone started all 4 services; api and web answered 200). `make test` and `make seed` stop with a clear message until their tasks are built.
- P1-T03: GET /api/v1/health answers `{"status": "ok"}` (proof: `make test` → 1 passed; `curl http://127.0.0.1:8000/api/v1/health` on the running stack → 200). Route added to API_SPEC §3.13. `make test` now runs pytest.
- P1-T04: first tables (hotels, roles, users, staff, shifts, audit_log) through Alembic migration 0001 (proof: `make test` → 8 passed on real PostgreSQL 18; `\dt` in the db container lists them). Rules held by the database are tested: same-hotel role, unique role per hotel, shift end after start, one email across hotels (D-009). Health check now answers 503 when the database is down (proof: curl 200, stop db → 503, start db → 200). Rooms come in P1-T07; the admin login is used until P1-T06.
- P1-T08: api and worker write JSON log lines (structlog 26.1.0). Passwords, PINs, tokens, emails, phones and guest fields are masked before a line is written. Every call gets one ID, sent back in the `X-Request-ID` header and written in its log line (proof: `make test` → 10 passed, incl. tests/test_logs.py with a fake guest name; on the running stack `curl -i /api/v1/health` header ID = the `request_id` in `docker compose logs api`; worker logs `{"event": "worker_idle", ...}`).
- Sub-phase 1.2 done: health check answers, first migration runs, logs have no secrets or guest IDs.
- P1-T05: login. Web roles log in with email + password; staff and maintenance log in on the phone with a PIN. 5 wrong PINs lock the person for 5 minutes, and 5 wrong PINs on one phone lock that phone. Manager, supervisor and admin can reset a PIN (it is audited, the PIN is never stored in the audit). Every route uses one shared role check (a test fails if a route has none). Errors have one shape (proof: `sg docker -c "uv run pytest -q"` → 30 passed, incl. tests/test_auth.py). Small choices in D-010.
- P1-T06: hotel walls. Every hotel table hides other hotels' rows inside the database (row-level security, forced). The API now logs in as `hk_app` (not owner, not superuser, no BYPASSRLS); a one-time `migrate` service runs migrations as the owner. Raw SQL as `hk_app` set to hotel A sees 0 rows of hotel B; no hotel set sees nothing; writing into hotel B fails; the app cannot change or delete audit rows (proof: `sg docker -c "uv run pytest -q"` → 37 passed, incl. tests/test_rls.py; live: health 200, `pg_stat_activity` shows the api as `hk_app`, 6 tables forced). Choices in D-011. `test_background_job_sets_hotel` waits for the first job (D-008).
- P1-T07: fake demo data. `make seed` adds Demo Hotel A (50 rooms, 17/17/16 on 3 floors, 13 people) and Demo Hotel B (5 rooms, 1 person per role), with a new `rooms` table (migration 0003, hotel walls on, no delete). Logins are random and printed once; only hashes are stored. A second run changes nothing (proof: 50 passed; a throwaway `make seed` run twice; every printed login works with the right role and hotel).
- P1-T09: website skeleton. Email login (L-01), names list + PIN pad with lock message (L-02), a `/?hotel=` setup link saved on the phone, 6 empty role screens with Log out, all words in one language file, an update bar and app icons (it can be installed like an app). `make seed` prints the phone setup links; `make check` builds the website (proof: make check green, 50 passed + web build PASS; live run at desktop and phone size with axe 0 serious/critical; screenshots P1-T09-*.png). QA Army fixed 3 must-fix items (ISS-005 to ISS-007); open notes ISS-008 to ISS-014. Choices in D-018. ISS-016 fixed after owner approval: a masked PIN field behind the pad, so a keyboard, paste and Enter work (docs/evidence/phase-1/ISS-016-qa-report.md); ISS-018 (password saving on shared phones) fixed after owner approval: PIN autocomplete off, PIN cleared after login and log out; not committed.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [ ] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); security notes cleared.
- [ ] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-1/.
- [ ] Every "must never" rule touched has a passing test.
- [ ] No skipped tests without an ISSUES.md entry.
- [ ] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green; CI is green.
- [ ] Simple Report sent.
- [ ] Every role logs in and sees only its own screens (desktop and phone).
- [ ] A user of hotel 1 cannot see any row of hotel 2 (test).

## Log

Session logs: [logs/phase-1/](../../logs/phase-1/) (one file per session: `YYYY-MM-DD-session.md`).

- 2026-12-08 — [session log](../../logs/phase-1/2026-12-08-session.md): owner said "approved" → Phase 1 started; P1-T01 done.
- 2026-12-08 — P1-T02 done: Docker Compose with 4 services; D-008 (no queue container in Phase 1, X1 open).
- 2026-12-08 — P1-T10 done. Sub-phase 1.1 finished: `make up` starts every service from a clean clone.
- 2026-12-08 — P1-T03 done: health check at /api/v1/health with a test; sub-phase 1.2 started.
- 2026-12-08 — P1-T04 done: first tables + migrations; D-009 (one login email across hotels).
- 2026-12-08 — P1-T08 done: JSON logs with request ID and masking. Sub-phase 1.2 finished; 1.3 starts.
- 2026-12-08 — P1-T05 done: password and PIN login, PIN lock, PIN reset, shared role check; D-010.
- 2026-12-08 — P1-T06 done: hotel walls (RLS), api runs as hk_app, migrate service; D-011.
- 2026-12-09 — P1-T07 done: seed for 2 hotels and the rooms table; D-016, PI-27, PI-28. [session log](../../logs/phase-1/2026-12-09-session.md).
- 2026-12-09 — P1-T09 done: website skeleton with login and empty role screens; D-018; ISS-001 to ISS-014. [session log](../../logs/phase-1/2026-12-09-session.md).
