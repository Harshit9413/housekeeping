# Project map

Made 2026-12-09 in Phase 1 of the agentic audit (read-only). Branch `phase-1`. Written from the files as they stand, including uncommitted work from another session (0003_rooms.py, db/seed.py, tests/test_seed.py).

**Size:** about 1,900 lines of code and tests (api 373, db 569, worker 11, tests 666, scripts 225, web 11). Most of the project is design docs.

**Big fact:** the app has login, roles, hotel walls (row-level security) and the first tables. **No agent, Orchestrator, queue or AI call exists in code yet.** They are designed in docs and scheduled for Phases 2–6 (docs/PHASES.md:61, :118, :144, :168).

## Folders

| Folder | Purpose | Key files | Entry point | Depends on | Tests |
|---|---|---|---|---|---|
| `api/` | FastAPI backend (the web server) | `main.py` (app, error shape, request ID, health), `auth.py` (password + PIN login, lockout, PIN reset, role check), `logs.py` (JSON logs with masking) | `api.main:app` (api/main.py:19) | fastapi, structlog, argon2-cffi, sqlalchemy, `db/` | tests/test_auth.py (18), test_health.py (2), test_logs.py (2) |
| `db/` | Database: connection, models, migrations, demo data | `__init__.py` (engine, `hotel_tx` sets the hotel for row-level security, db/__init__.py:18-31), `models.py` (hotels, roles, users, staff, shifts, audit_log, rooms), `seed.py` | `alembic upgrade head`; `python -m db.seed` (via `make seed`) | sqlalchemy 2, alembic, psycopg 3 | tests/test_migrations.py (9), test_rls.py (8), test_seed.py (9) |
| `db/migrations/versions/` | Database changes in order | `0001_first_tables.py`, `0002_hotel_walls.py` (hk_app role, RLS policies, SECURITY DEFINER lookups at :44-50), `0003_rooms.py` (uncommitted) | Alembic | — | test_migrations.py (up/down/up) |
| `worker/` | Background worker. **Idle placeholder**: no queue until X1 is decided (worker/__main__.py:8) | `__main__.py` | `python -m worker` | `api.logs` | none |
| `web/` | Frontend. **Placeholder only**: one HTML page, Vite dev script | `index.html`, `package.json`, `Dockerfile` | `npm run dev` | vite ^8.4.1 | none (scripts/check.sh:18) |
| `web/node_modules/` | Vendored npm packages (generated) | — | — | — | — |
| `tests/` | pytest on a throwaway real PostgreSQL (testcontainers) | `conftest.py` | `make test` → `uv run pytest -q` | pytest 9.2.0, testcontainers 4.15.0, httpx | 48 test functions |
| `scripts/` | Checks | `check.sh` (runs all checks; lint/format/typecheck print NOT AVAILABLE, :19-21), `check_phases.py` (phase file format) | `make check` | python3, uv | — |
| `docs/` | Plan, design, decisions, tracking (source of truth: PROJECT_PLAN.md, never edited) | PROJECT_PLAN, DECISIONS, AGENT_CONTRACTS, EVENTS, ARCHITECTURE, DATA_MODEL, PERMISSIONS, TEST_PLAN, TRACEABILITY, PHASES, PROGRESS, WORK_DIARY | — | — | `check_phases.py` |
| `docs/research/` | Sourced research A–I + examples | C-multi-agent-design.md, E-ai.md, I-security-privacy.md | — | — | — |
| `docs/phases/`, `logs/phase-N/`, `docs/evidence/phase-N/` | Per-phase tasks, session logs, proof | — | — | — | — |
| `docs/agentic/` | This audit (new) | the four Phase 1 files | — | — | — |
| `.claude/agents/` | 17 Claude Code helper agents for building the project (not product agents) | see AGENT_INVENTORY.md §3 | — | — | — |
| `.claude/skills/` | 13 project skills (rules for each area) | agent-contract, ai-gateway, qa-army, … | — | — | — |
| root | Run and build | `Makefile`, `docker-compose.yml`, `Dockerfile`, `pyproject.toml`, `uv.lock`, `.env.example` (names only: POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, SESSION_SECRET, HK_APP_PASSWORD) | `make up` / `make test` / `make seed` / `make check` | Docker, uv | — |
| `__pycache__/` (several) | Generated Python bytecode | — | — | — | — |

## Not present

- No CI (no `.github/`).
- No `.mcp.json`. No LangSmith or OpenTelemetry config.
- No LLM SDK in `pyproject.toml` or `uv.lock` (checked: no anthropic, openai, langchain).
- No lint, format or typecheck tool (scripts/check.sh:19-21).
