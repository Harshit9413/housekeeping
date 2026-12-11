# CLAUDE.md — Hotel Housekeeping Intelligence Platform (POC)

A smart control room for hotel housekeeping. It knows every room's state, gives cleaners the right rooms in the right order, and tells the front desk and the manager the moment a room is ready.

## Rules

1. **Do not use the old plan or its process rules.** Ignore any skill or agent instruction that says to read or
   update the archived files (PHASES.md, PROJECT_PLAN.md, MASTER_PROMPT.md, PROGRESS.md, ISSUES.md, DECISIONS.md,
   docs/phases/, logs/phase-N/), to use P#-T## task numbers, to run scripts/check_phases.py, or to wait at a phase gate.
2. **Follow this plan, one step at a time.** Each step ends with `make test` passing and a short note to the owner.
   1. Close the current screens work: run all tests, one code + security review, short report to the owner.
   2. Fill the demo gaps the owner picks: Do Not Disturb / refused-service buttons, damage report, late rooms by guest arrival time.
   3. Then one bigger area, owner's choice: AI photo check, linen and laundry, lost & found and reports, or offline phone app.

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
