# P2-T05 — Job queue and workers: plan (simple POC)

Date: 2026-12-10 · Risk: Major (database, worker, X1 decision) · Status: approved by owner ("a+go", X1 = A); built in P2-T05 (D-023)

Sources: docs/research/D-backend.md §4 (queue options, fetched 2026-12-07), plan §6 line 189/193, D-008, D-022.
No new web research: D §4 already compares the options.

## Decision needed first: X1 (where the queue lives)

| Option | New things | Saves job in the same step as the change? | Note |
|---|---|---|---|
| **A. Postgres, no library (recommended)** | 1 table, ~40 lines | Yes | Uses `FOR UPDATE SKIP LOCKED` (Postgres built-in: two workers never take the same job) |
| B. Postgres + Procrastinate or PgQueuer | 1 library + its own tables | Yes | More features (retries, timers) we do not need yet |
| C. Redis (plan §6) | 1 container + 1 library | **No** — a job could be saved without its change, or the other way round | Plan line 193 |

Option A goes against plan §6 ("Redis: job queue"). If chosen, it is recorded as D-023. Redis can come back later if one Postgres is not enough.

## What gets built (option A, simple POC)

1. **Jobs table `jobs`** (migration 0005), same shape as `events_outbox`: hotel_id, kind (e.g. `room.check_ready`), payload (IDs only), status `pending` / `done` / `failed`. Hotel wall (forced), no DELETE.
2. **Add a job:** `db/jobs.py` `add_job(c, hotel_id, kind, payload, by)` — inside the caller's own step, like `add_event`.
3. **Take a job:** one small database function `next_job()` that gives the worker only the id and hotel of the oldest pending job and locks it (same idea as `hotel_of_user` in 0002). The worker then sets that hotel and works inside the wall.
4. **Run a job:** `run_one(handlers)` runs the job's handler; success → `done`, error → `failed`. A crash before the end undoes everything, so the job stays `pending`.
5. **Worker:** `worker/__main__.py` loop: run one job; if none, wait 1 second. No handlers yet (agents come later); an unknown kind → `failed`. docker-compose.yml: give the worker the same `hk_app` database login as the api.

## Not built (add later if needed)

Retries, timers, priorities, LISTEN/NOTIFY, a `running` status, a dashboard, and the outbox sender. The Orchestrator and real agent handlers come in later tasks.

## Tests first (tests/test_jobs.py)

- add a job → `run_one` → `done`
- handler error → `failed`
- unknown kind → `failed`
- nothing pending → `run_one` returns False
- two workers at once → each job runs once (SKIP LOCKED)
- job added in a step that is undone → never runs
- hotel A cannot see hotel B's jobs; bad status refused
- `jobs` added to the table lists in tests/test_rls.py and tests/test_migrations.py

## Files

New: db/migrations/versions/0005_jobs.py, db/jobs.py, tests/test_jobs.py.
Changed: db/models.py (Job model), worker/__main__.py, docker-compose.yml (worker env), test table lists, tracking docs, D-023.
