# CLAUDE.md — Hotel Housekeeping Intelligence Platform (POC)

A smart control room for hotel housekeeping. It knows every room's state, gives cleaners the right rooms in the right order, and tells the front desk and the manager the moment a room is ready.

## Rules

None yet. The owner will give new rules later.

## Where things are

| What | Where |
|---|---|
| API (FastAPI) | api/ |
| Worker, Orchestrator, agents | worker/orchestrator.py, worker/agents/ |
| Database code and migrations | db/, db/migrations/versions/ |
| Web screens (Next.js) | web/src/ |
| Tests | tests/ (pytest), tests/e2e/ (Playwright) |
| Demo script (15-minute story) | DEMO_SCRIPT.md |
| Final report (success measures, POC-only list) | FINAL_REPORT.md |
| Old docs, plans, phases, logs (not used) | archive/ |

## Run and test

- Start the app: `make up` (needs `HK_APP_PASSWORD` in .env), then open http://127.0.0.1:8000/api/v1/health
- Stop the app: `make down`
- Run the tests: `make test` (starts a throwaway PostgreSQL in Docker)
- Fake demo data: `make seed` (after `make up`; runs once and prints the test logins once, so copy them)
- All checks: `make check` (its "phase files" step now fails, because the phase files moved to archive/; ignore that step)
