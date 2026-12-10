# Progress

| Task ID | Phase | Title | Owner agent | Status | Files | Tests | Updated | Notes |
|---------|-------|-------|-------------|--------|-------|-------|---------|-------|
| P0-T01 | 0 | Tool check (Step 0) | project-manager | done | logs/phase-0/2026-12-07-session.md | — | 2026-12-07 | 7 tools missing; none block Phase 0 |
| P0-T02 | 0 | Save plan + master prompt, write PLAN_ISSUES | project-manager | done | docs/PROJECT_PLAN.md, docs/MASTER_PROMPT.md, docs/PLAN_ISSUES.md | — | 2026-12-07 | 17 plan issues |
| P0-T03 | 0 | Create 12 sub-agents | project-manager | done | .claude/agents/ | — | 2026-12-07 | |
| P0-T04 | 0 | Create 12 project skills | project-manager | done | .claude/skills/ | read-through only | 2026-12-08 | |
| P0-T05 | 0 | Research topics A–I + summary | researcher | done | docs/research/, docs/RESEARCH_SUMMARY.md | — | 2026-12-07 | Awaiting owner review; no plan changes |
| P0-T06 | 0 | Planning documents | architect, docs-writer | done | docs/, CLAUDE.md, docs/FLOWS.md, docs/TRACEABILITY.md | test-name cross-check | 2026-12-08 | |
| P0-T07 | 0 | Phase files, phase logs and phase checker | project-manager | done | docs/PHASES.md, docs/phases/, logs/, docs/evidence/, scripts/check_phases.py | check_phases.py --self-test | 2026-12-08 | |
| P0-T08 | 0 | Simple Report + 10-line plan summary; wait for "approved" | project-manager | done | docs/DECISIONS.md (D-007), logs/phase-0/2026-12-08-session.md | check_phases.py | 2026-12-08 | Owner said "approved"; PI-18 … PI-26 accepted (D-007) |
| P1-T01 | 1 | Repo folders (api, worker, web, tests) | devops-engineer | done | api/, worker/, web/, tests/, tests/e2e/, docs/ARCHITECTURE.md §8 | `ls` (folders exist) | 2026-12-08 | db/ comes in P1-T04 |
| P1-T02 | 1 | Docker Compose: api, worker, db (PostgreSQL 18 + pgvector), queue store (Redis or Postgres — X1 open), web | devops-engineer | done | docker-compose.yml, Dockerfile, .dockerignore, pyproject.toml, uv.lock, api/main.py, worker/__main__.py, web/ (package.json, package-lock.json, index.html, Dockerfile), .env.example, docs/DECISIONS.md D-008, docs/TECH_STACK.md §4 | `docker compose ps`: db healthy, api/worker/web running; api /docs 200; web page loads; db PostgreSQL 18.7 | 2026-12-08 | No queue container: D-008 (X1 still open) |
| P1-T03 | 1 | FastAPI skeleton with a health check | backend-engineer | done | api/main.py, tests/test_health.py, pyproject.toml, uv.lock, Makefile, docs/API_SPEC.md, docs/TECH_STACK.md | tests/test_health.py (1 passed) | 2026-12-08 | GET /api/v1/health; DB check comes in P1-T04 |
| P1-T04 | 1 | First database migrations (Alembic, plain SQLAlchemy 2 — X8) | database-engineer | done | db/__init__.py, db/models.py, db/migrations/ (env.py, script.py.mako, versions/0001_first_tables.py), tests/conftest.py, tests/test_migrations.py, tests/test_health.py, api/main.py, pyproject.toml, uv.lock, Dockerfile, docker-compose.yml, docs/DECISIONS.md D-009, docs/API_SPEC.md, docs/TRACEABILITY.md | 8 passed (real Postgres via testcontainers); `make up` + curl health 200, db stopped → 503 | 2026-12-08 | Tables: hotels, roles, users, staff, shifts, audit_log. Rooms come in P1-T07. api + migrations use the admin login until P1-T06 (RLS). IDs use uuidv7(). api runs `alembic upgrade head` on start. D-009 (one email across hotels) |
| P1-T05 | 1 | Login for all 6 roles; PIN login on phones; lock after too many wrong PINs | backend-engineer | done | api/auth.py, api/main.py, tests/test_auth.py, pyproject.toml, uv.lock, .env.example, docker-compose.yml, docs/DECISIONS.md D-010, docs/API_SPEC.md, docs/TECH_STACK.md | tests/test_auth.py (30 passed in total, real Postgres) | 2026-12-08 | Password login (web roles), PIN login (staff, maintenance), lock after 5 wrong PINs per person and per phone, PIN reset by manager/supervisor/admin, one role check on every route, one error shape. Choices in D-010. Owner must add SESSION_SECRET to .env |
| P1-T06 | 1 | Hotel separation in the database (row-level security; app is not the table owner) | database-engineer | done | db/migrations/versions/0002_hotel_walls.py, db/migrations/env.py, db/__init__.py, api/auth.py, tests/conftest.py, tests/test_rls.py, tests/test_auth.py, tests/test_migrations.py, docker-compose.yml, .env.example, docs/DECISIONS.md D-011, docs/DATA_MODEL.md, docs/TEST_PLAN.md | 37 passed (real Postgres, app as hk_app); live: health 200, api login = hk_app, 6 tables forced | 2026-12-08 | RLS forced on hotels, roles, users, staff, shifts, audit_log. Owner must add HK_APP_PASSWORD to .env. test_background_job_sets_hotel waits for the first job (D-008) |
| P1-T07 | 1 | Seed script with 2 hotels (X3). Hotel 1: 50 rooms on 3 floors, 8 cleaners, 2 maintenance, 1 supervisor, 1 front desk, 1 manager. Size of hotel 2: Proposal — to decide | database-engineer | done | db/seed.py, db/models.py, db/migrations/versions/0003_rooms.py, Makefile, tests/test_seed.py, tests/test_migrations.py, tests/test_rls.py, docs/DECISIONS.md D-016, docs/DATA_MODEL.md, docs/TEST_PLAN.md, docs/TRACEABILITY.md | 50 passed (real Postgres); make check green; throwaway `make seed` twice: first adds data, second says "Already seeded" | 2026-12-09 | Hotel 2 size decided: small, 5 rooms (D-016). PI-14 accepted, new PI-27 and PI-28. QA report: docs/evidence/phase-1/P1-T07-qa-report.md |
| P1-T08 | 1 | Structured logging (no secrets, no guest IDs) | backend-engineer | done | api/logs.py, api/main.py, worker/__main__.py, tests/test_logs.py, tests/test_health.py, pyproject.toml, uv.lock, docker-compose.yml, docs/TECH_STACK.md, docs/API_SPEC.md, docs/TRACEABILITY.md | 10 passed (real Postgres); live stack: X-Request-ID header = request_id in the api log line; worker logs JSON | 2026-12-08 | structlog 26.1.0. Secrets and guest fields masked by key name at any depth. Uvicorn access log off (our own request log replaces it) |
| P1-T09 | 1 | Web app skeleton (React + TS + Vite + Tailwind + i18next + PWA) with login and empty screens per role | frontend-engineer | done | web/ (package.json, package-lock.json, vite.config.ts, tsconfig.json, index.html, Dockerfile, .dockerignore, public/ icons, src/ App.tsx, Login.tsx, PinLogin.tsx, RoleHome.tsx, UpdateBar.tsx, api.ts, i18n.ts, locales/en.json, main.tsx, index.css), db/seed.py, scripts/check.sh, .claude/skills/frontend/SKILL.md, docs/TECH_STACK.md, docs/DECISIONS.md D-018, docs/ISSUES.md ISS-001..017, docs/research/P1-T09-web-skeleton.md | make check green (phase files PASS, 50 passed, web build PASS); live run on a throwaway stack: L-01, L-02, PIN lock and all 6 role screens at desktop + phone, axe 0 serious/critical, 23 screenshots | 2026-12-09 | Playwright tests in the repo come in P1-T12. Real phones need HTTPS (ISS-010). QA report: docs/evidence/phase-1/P1-T09-qa-report.md. ISS-016 (typing field behind the PIN pad) fixed after owner approval: docs/evidence/phase-1/ISS-016-qa-report.md |
| P1-T10 | 1 | Makefile: `make up`, `make test` | devops-engineer | done | Makefile | Clean clone: `make up` made .env from .env.example and started db (healthy), api, worker, web; api /docs 200; web 200. `make test` fails on purpose (no tests yet) | 2026-12-08 | Also `make down`, `make seed` (seed fails on purpose until P1-T07). `make test` gets real tests in sub-phase 1.2 |
| P1-T11 | 1 | CI (runs the tests on every push) | devops-engineer | done | .github/workflows/ci.yml, docs/research/P1-T11-ci.md | actionlint 0 errors; clean-copy dry run `npm ci --prefix web` + `UV_LOCKED=1 make check`: phase PASS, 50 passed, web build PASS | 2026-12-09 | Owner approved Phase 1 (2026-12-10). Committed, not pushed: the first GitHub run has not been seen yet |
| P1-T12 | 1 | Playwright project in tests/e2e (X4), desktop + phone, seed test that logs in as each role | qa-engineer | done | playwright.config.ts, package.json, package-lock.json, tests/e2e/stack.ts, tests/e2e/seed.spec.ts, tests/e2e/compose.e2e.yml, Makefile, scripts/check.sh, .gitignore, docs/TEST_PLAN.md, docs/ISSUES.md ISS-022..024 | `make e2e` 18 passed (desktop + phone), 0 skipped; mutation caught; leak test passed; `make check` 50 passed | 2026-12-10 | Owner approved Phase 1 (2026-12-10). QA report: docs/evidence/phase-1/P1-T12-qa-report.md |
| P1-T13 | 1 | Run init-agents (Playwright test agents) | qa-engineer | done | .claude/agents/playwright-test-{planner,generator,healer}.md, .mcp.json, specs/README.md | installed; healer has project rules (ISS-022); not used yet | 2026-12-10 | Owner approved Phase 1 (2026-12-10); kept in repo. Block run-any-code tool still to decide |
| P1-T14 | 1 | Test report in docs/evidence/phase-1/TEST_REPORT.md | qa-engineer | done | docs/evidence/phase-1/TEST_REPORT.md, P1-T12-*.png (12) | report written with real counts and known gaps | 2026-12-10 | Owner approved Phase 1 (2026-12-10) |
| P1-T15 | 1 | Code review | lead-reviewer | skipped | — | — | 2026-12-10 | Owner skipped it (D-019) |
| P1-T16 | 1 | Security review | security-reviewer | skipped | — | — | 2026-12-10 | Owner skipped it (D-019) |
| P1-T17 | 1 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | skipped | — | — | 2026-12-10 | Owner skipped it (D-019) |
| P2-T04 | 2 | Standard events + outbox table | database-engineer | done | db/models.py, db/events.py, db/migrations/versions/0004_events_outbox.py, tests/test_events_outbox.py | make test 65 passed; make check passed; QA Army GO (docs/evidence/phase-2/P2-T04-qa-report.md) | 2026-12-10 | Simple POC, five features only (D-022); waiting for owner review and commit approval |
| P2-T05 | 2 | Job queue and workers (tool depends on X1) | backend-engineer | done | `make check` passed; 77 passed | docs/evidence/phase-2/P2-T05-qa-report.md | 2026-12-10 | X1 = A, Postgres jobs table (D-023); approved by owner 2026-12-10; committed 26bdda0 (not pushed). Second QA round: 1 MAJOR fixed (a bad handler could freeze the queue) + 1 minor; 14 job tests pass; second-round fix committed on owner approval (not pushed) |
| P2-T06 | 2 | Idempotency (same event twice is ignored); catch-up poll removed with 2.1 (D-020) | backend-engineer | done | db/events.py, tests/test_events_outbox.py | `make check` passed; 87 passed; test_webhook_same_event_once passes; docs/evidence/phase-2/P2-T06-qa-report.md | 2026-12-10 | Plan approved by owner 2026-12-10; simple POC (a new event adds one `event.route` job, a duplicate adds none); committed on owner approval (not pushed) |
| P2-T07 | 2 | agent_runs log table (X7) | database-engineer | done | db/agent_runs.py, db/models.py, db/migrations/versions/0006_agent_runs.py, tests/test_agent_runs.py | `make check` passed; 87 passed; 0 model drift; docs/evidence/phase-2/P2-T07-qa-report.md | 2026-12-10 | Plan approved by owner 2026-12-10; QA fixes ISS-025, ISS-026; notes for P2-T10 in ISS-027; committed on owner approval (not pushed) |
| P2-T08 | 2 | Room states: occupancy, condition, flags, history | database-engineer | done | db/rooms.py, db/models.py, db/migrations/versions/0007_room_states.py, tests/test_room_states.py | `make check` passed; 102 passed; docs/evidence/phase-2/P2-T08-qa-report.md | 2026-12-10 | Plan approved by owner 2026-12-10 ("2.3 Room states and rules  ok you continue on this and not make this more complex his"); simple POC; board_state left for P2-T10..T13 (PI-01); notes in ISS-028, ISS-029; committed on owner approval (a824ad8, not pushed) |
| P2-T09 | 2 | Readiness rule engine R1–R6 with per-hotel settings | backend-engineer | done | worker/agents/a04_readiness/rules.py, db/models.py, db/migrations/versions/0008_readiness_rules.py, db/seed.py, tests/test_readiness_rules.py | `make check` passed; 139 passed | 2026-12-10 | Owner approved plan ("1 yes, 2 yes, 3 yes", "you build"; D-024). QA: docs/evidence/phase-2/P2-T09-qa-report.md. Not committed (D-012). Old local demo DB needs reset + seed to get rules (ISS-030) |
| P2-T10 | 2 | Orchestrator (fixed code flow) | backend-engineer | todo | — | — | 2026-12-10 | Owner approved decisions 1–3; simplified plan waiting for owner approval (docs/research/P2-T10-T13-orchestrator-agents.md) |
| P2-T11 | 2 | Agent #2 Cleaning Priority | backend-engineer | todo | — | — | 2026-12-10 | Owner approved decisions 1–3; simplified plan waiting for owner approval (docs/research/P2-T10-T13-orchestrator-agents.md) |
| P2-T12 | 2 | Agent #1 Room Assignment (with a reason for each choice) | backend-engineer | todo | — | — | 2026-12-10 | Owner approved decisions 1–3; simplified plan waiting for owner approval (docs/research/P2-T10-T13-orchestrator-agents.md) |
| P2-T13 | 2 | Agent #4 Room Readiness (the only one that sets Ready) + its "must never" test | backend-engineer | todo | — | — | 2026-12-10 | Owner approved decisions 1–3; simplified plan waiting for owner approval (docs/research/P2-T10-T13-orchestrator-agents.md) |
| P2-T14 | 2 | Proof test: checkout → prioritised → assigned with reason → clean + inspection pass → Ready | qa-engineer | todo | — | — | 2026-12-08 | |
| P2-T15 | 2 | Test report in docs/evidence/phase-2/TEST_REPORT.md | qa-engineer | todo | — | — | 2026-12-08 | |
| P2-T16 | 2 | Code review | lead-reviewer | todo | — | — | 2026-12-08 | |
| P2-T17 | 2 | Security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P2-T18 | 2 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — | — | 2026-12-08 | |
| P3-T01 | 3 | Staff "My rooms" screen | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T02 | 3 | Checklists per cleaning type | backend-engineer | todo | — | — | 2026-12-08 | |
| P3-T03 | 3 | Start / Pause / Finish buttons | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T04 | 3 | Photos linked to checklist items (location data removed; files not in the database) | backend-engineer | todo | — | — | 2026-12-08 | |
| P3-T05 | 3 | Damage report | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T06 | 3 | DND and refused-service buttons | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T07 | 3 | Supply requests | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T08 | 3 | Offline queue (vite-plugin-pwa + Dexie) + one offline clash rule (O5) | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T09 | 3 | Live supervisor board (SSE) | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T10 | 3 | Drag to reassign, with an over-limit warning | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T11 | 3 | Show delayed tasks by arrival time | backend-engineer | todo | — | — | 2026-12-08 | |
| P3-T12 | 3 | Front Desk board + "rush this room" | frontend-engineer | todo | — | — | 2026-12-08 | |
| P3-T13 | 3 | Playwright tests for every screen at phone and desktop size | qa-engineer | todo | — | — | 2026-12-08 | |
| P3-T14 | 3 | Test report in docs/evidence/phase-3/TEST_REPORT.md | qa-engineer | todo | — | — | 2026-12-08 | |
| P3-T15 | 3 | Code review | lead-reviewer | todo | — | — | 2026-12-08 | |
| P3-T16 | 3 | Security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P3-T17 | 3 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — | — | 2026-12-08 | |
| P4-T01 | 4 | AI gateway: vision, text, speech-to-text, embeddings scaffold, cost log (ai_calls), per-hotel limits, fake mode (provider: X2 open) | ai-engineer | todo | — | — | 2026-12-08 | |
| P4-T02 | 4 | Agent #3 Room Inspection; "needs review" = score below threshold OR a code rule fires (X6) | ai-engineer | todo | — | — | 2026-12-08 | |
| P4-T03 | 4 | Agent #5 Damage Reporting with voice notes and guest-charge drafts | ai-engineer | todo | — | — | 2026-12-08 | |
| P4-T04 | 4 | Approvals inbox (guest charges go here) | backend-engineer | todo | — | — | 2026-12-08 | |
| P4-T05 | 4 | Agent #6 Maintenance Coordination with room blocks | backend-engineer | todo | — | — | 2026-12-08 | |
| P4-T06 | 4 | Maintenance app ("after" photo before Done when required) | frontend-engineer | todo | — | — | 2026-12-08 | |
| P4-T07 | 4 | Inspection review screen: Approve / Send back / Override with reason | frontend-engineer | todo | — | — | 2026-12-08 | |
| P4-T08 | 4 | Optional staff intake | frontend-engineer | todo | — | — | 2026-12-08 | |
| P4-T09 | 4 | Build the labelled 50-photo test set (clean, dirty, damaged, blurry) and score agreement with a person (O2) | ai-engineer | todo | — | — | 2026-12-08 | |
| P4-T10 | 4 | Check the 50-photo result and report it (O2) | qa-engineer | todo | — | — | 2026-12-08 | |
| P4-T11 | 4 | CI uses fake AI mode only | devops-engineer | todo | — | — | 2026-12-08 | |
| P4-T12 | 4 | Test report in docs/evidence/phase-4/TEST_REPORT.md | qa-engineer | todo | — | — | 2026-12-08 | |
| P4-T13 | 4 | Code review | lead-reviewer | todo | — | — | 2026-12-08 | |
| P4-T14 | 4 | Security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P4-T15 | 4 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — | — | 2026-12-08 | |
| P5-T01 | 5 | Stock movements table | database-engineer | todo | — | — | 2026-12-08 | |
| P5-T02 | 5 | Agent #7 Linen Inventory (owns the stock count) | backend-engineer | todo | — | — | 2026-12-08 | |
| P5-T03 | 5 | Agent #9 Laundry Management (owns batches) + handover records | backend-engineer | todo | — | — | 2026-12-08 | |
| P5-T04 | 5 | Ownership rule test (#9 batches, #7 stock) | qa-engineer | todo | — | — | 2026-12-08 | |
| P5-T05 | 5 | Agent #8 Cleaning Supplies + supply-request routing | backend-engineer | todo | — | — | 2026-12-08 | |
| P5-T06 | 5 | Par alerts (stock below the set level) | backend-engineer | todo | — | — | 2026-12-08 | |
| P5-T07 | 5 | Forecast | backend-engineer | todo | — | — | 2026-12-08 | |
| P5-T08 | 5 | Purchase drafts → approvals inbox | backend-engineer | todo | — | — | 2026-12-08 | |
| P5-T09 | 5 | Inventory and laundry screens | frontend-engineer | todo | — | — | 2026-12-08 | |
| P5-T10 | 5 | Test report in docs/evidence/phase-5/TEST_REPORT.md | qa-engineer | todo | — | — | 2026-12-08 | |
| P5-T11 | 5 | Code review | lead-reviewer | todo | — | — | 2026-12-08 | |
| P5-T12 | 5 | Security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P5-T13 | 5 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — | — | 2026-12-08 | |
| P6-T01 | 6 | Agent #10 Staff Performance: every measure shows its formula | backend-engineer | todo | — | — | 2026-12-08 | |
| P6-T02 | 6 | Agent #11 Lost & Found: matching with pgvector | ai-engineer | todo | — | — | 2026-12-08 | |
| P6-T03 | 6 | Lost & Found: ID check logged (never stored), holding-period reminder, return approval | backend-engineer | todo | — | — | 2026-12-08 | |
| P6-T04 | 6 | Agent #12 Analytics: SQL only, AI summaries clearly labelled | ai-engineer | todo | — | — | 2026-12-08 | |
| P6-T05 | 6 | Manager dashboard: every item in plan §7.1, incl. floor map and AI cost | frontend-engineer | todo | — | — | 2026-12-08 | |
| P6-T06 | 6 | Test report in docs/evidence/phase-6/TEST_REPORT.md | qa-engineer | todo | — | — | 2026-12-08 | |
| P6-T07 | 6 | Code review | lead-reviewer | todo | — | — | 2026-12-08 | |
| P6-T08 | 6 | Security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P6-T09 | 6 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — | — | 2026-12-08 | |
| P7-T01 | 7 | Second language | frontend-engineer | todo | — | — | 2026-12-08 | |
| P7-T02 | 7 | Time zones per hotel | backend-engineer | todo | — | — | 2026-12-08 | |
| P7-T03 | 7 | Data retention jobs (delete old data on time) | backend-engineer | todo | — | — | 2026-12-08 | |
| P7-T04 | 7 | Rate limits | backend-engineer | todo | — | — | 2026-12-08 | |
| P7-T05 | 7 | Full security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P7-T06 | 7 | Quality targets from plan §8 | qa-engineer | todo | — | — | 2026-12-08 | |
| P7-T07 | 7 | Full Playwright regression on desktop and phone | qa-engineer | todo | — | — | 2026-12-08 | |
| P7-T08 | 7 | docs/DEMO_SCRIPT.md (15-minute story) | docs-writer | todo | — | — | 2026-12-08 | |
| P7-T09 | 7 | One-page guide per role | docs-writer | todo | — | — | 2026-12-08 | |
| P7-T10 | 7 | Final report: result for every success measure + list of what is POC-only | project-manager | todo | — | — | 2026-12-08 | |
| P7-T11 | 7 | Test report in docs/evidence/phase-7/TEST_REPORT.md | qa-engineer | todo | — | — | 2026-12-08 | |
| P7-T12 | 7 | Code review | lead-reviewer | todo | — | — | 2026-12-08 | |
| P7-T13 | 7 | Security review | security-reviewer | todo | — | — | 2026-12-08 | |
| P7-T14 | 7 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — | — | 2026-12-08 | |
