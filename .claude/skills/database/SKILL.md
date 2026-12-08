---
name: database
description: Database rules for this housekeeping project — PostgreSQL 18, plain SQLAlchemy 2, Alembic migrations, hotel_id on every row, row-level security, pgvector, the agent_runs / ai_calls / audit_log tables, and the 2-hotel seed. Use this whenever you add or change a table, a column, a migration, a query, seed data or an index in this repo, even "just one column", because hotel separation and traceability live here.
---

# Database

Full detail: **docs/DATA_MODEL.md** (tables and columns). Sources: research D and I, D-006.

## Stack

PostgreSQL 18 (not 19 yet; pgvector support there is not verified) + pgvector 0.8.7. **Plain SQLAlchemy 2.1.10** with typed `Mapped[...]` models, not SQLModel (D-006 X8). Alembic 1.20.1 for every schema change.

## Rules

1. **Every change is an Alembic migration.** Never edit a live schema by hand. Check the auto-generated migration by reading it. Why: autogenerate misses things (renames, constraints).
2. **`hotel_id` on every row** of every hotel-owned table. Why: two hotels must never see each other.
3. **Row-level security on every hotel table.** The app connects as a **non-owner role**. Why: the table owner skips RLS, so RLS does nothing if the app is the owner (PostgreSQL docs).
4. **Put rules in the database when it can hold them:** UNIQUE, CHECK, foreign keys, NOT NULL. Example: `UNIQUE(hotel_id, pms_source, external_event_id)` on `pms_events`. Why: code can race; constraints cannot.
5. **Naming:** plural `snake_case` tables, `<thing>_id` foreign keys, `created_at` / `updated_at` in UTC.
6. **Rooms carry a version number.** Bump it on every condition change. Why: offline phones and PMS events use it to spot clashes and order.
7. **Never store** photos (link only), ID images, secrets, or full guest personal data beyond what the plan needs.

## Trace tables (D-006 X7, no OpenTelemetry)

| Table | One row per |
|---|---|
| `agent_runs` | Agent run: agent, masked input, output, status, start/end, model, tokens, cost |
| `ai_calls` | AI provider call through the gateway: model, tokens, cost, time, fake/live |
| `audit_log` | Human or system action: who, what, when, why, before/after |

Plus room status history (who, when, why, rule version). These are append-only; never update or delete rows in them from app code.

## Open items (do not decide alone)

- Room types and credits table: **PI-15**. Maintenance teams and skills: **PI-16**. Cost limits per hotel: **M4**.
- Queue tables if the queue goes to Postgres: **X1**.

## pgvector

Used by #11 Lost & Found to find candidate matches. Code then scores them (PI-13 is open on the exact method). Keep the embedding model name next to each vector so a model change is visible.

## Seed data (`make seed`)

- **2 hotels** (D-006 X3), to prove they cannot see each other.
- Demo hotel: 50 rooms on 3 floors (17 / 17 / 16, PI-14 proposal), 8 cleaners, 2 maintenance, 1 supervisor, 1 front desk, 1 manager.
- Second hotel: small, enough to test separation.
- **Fake data only.** No real names, phones or emails. Seed is repeatable (running twice gives the same state).
- Test logins for each role, used by Playwright.

## Tests you must have

- Run on real Postgres (testcontainers 4.15.0).
- A user of hotel A cannot read or write hotel B rows, **with RLS on and the app role in use**.
- The app role is not the table owner (test it).
- `alembic upgrade head` then `alembic downgrade -1` works on a clean DB.
- Constraint tests for each UNIQUE/CHECK that guards a rule.
