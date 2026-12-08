---
name: backend-fastapi
description: Backend rules for this housekeeping project — FastAPI layout, auth (Argon2id, PIN lockout, cookies), permissions per role, SSE, photo upload with EXIF strip, structlog, and versions checked 2026-12-07. Use this whenever you add or change an API endpoint, a service, auth, a background job, an upload or the SSE stream in this repo, even a small route, so security and roles stay right.
---

# Backend (FastAPI)

Full detail: docs/API_SPEC.md (endpoints), docs/PERMISSIONS.md (who can do what), docs/ARCHITECTURE.md, docs/TECH_STACK.md. Sources: research D and I.

## Versions (checked 2026-12-07, D-002)

FastAPI 0.165.2 · SQLAlchemy 2.1.10 (plain, not SQLModel, D-006 X8) · Alembic 1.20.1 · Pydantic 2.14.4 · PostgreSQL 18 + pgvector 0.8.7 · structlog 26.1.0 · Ruff.

Before adding or bumping a library, check the official docs, PyPI page and licence, then write version + date in docs/TECH_STACK.md. context7 is not installed (D-002). Do not write library calls from memory.

## How to build a route

1. Check docs/API_SPEC.md and docs/PERMISSIONS.md first. If the route is not there, add it to the doc in the same task.
2. Pydantic models for request and response. Never return ORM objects directly. Why: hides fields by accident.
3. Check the role on the server for every route. Never trust the screen to hide a button. Why: anyone can call the API.
4. Scope every query to the user's `hotel_id`; row-level security backs it up (see `database`).
5. Write the audit row in the same transaction as the change (who, when, why).
6. Routes are thin. Logic lives in services or agents, so tests can call it without HTTP.

Front Desk is "view + rush request only"; it can never change a room status (PI-06, open, but treat as the rule).

## Auth

- Passwords and PINs: **Argon2id**, at least 19 MiB memory, 2 iterations, parallelism 1 (OWASP).
- PIN lockout: 5 wrong tries → 5-minute lock. Log each lock to `audit_log`. A supervisor can reset.
- Sessions: **HttpOnly, SameSite** cookies. No tokens in localStorage.
- **SSE uses the cookie** for auth, because the browser's EventSource cannot send a header.
- Live screens must update within 5 s of a change.

## Photos

- Re-encode every upload with Pillow (`ImageOps`) to strip EXIF (location data). Test that EXIF is gone.
- Store the file in S3-style storage (local disk in the POC). The database keeps **only the link**. Never a photo in the database.
- Default keep time: 90 days.
- Rooms only, never people. How to enforce it is **open (PI-11)**.
- **Never store ID images** (Lost & Found logs that an ID check happened, nothing more).

## Background work

The queue is **open (X1)**: Redis vs a Postgres queue (Procrastinate 3.12.0 / PgQueuer 2.3.1). Keep job code behind one small function so either fits. Never arq. Never Redis 8; Valkey if a cache is ever needed. Dramatiq only after its LGPL licence is checked.

## Logging

structlog, JSON lines. Never log secrets, guest names, guest IDs, full personal data or raw AI prompts with personal data. Mask first. Details: `logging-and-progress`.

## Config

Settings come from environment variables via one settings object. Keep `.env.example` complete. **Never read `.env`.**

## Security checks (run before review)

Bandit, pip-audit, gitleaks. Trivy and ZAP from the hardening phase. A finding is fixed or written in docs/ISSUES.md with a reason.

## Tests

- pytest with **real Postgres via testcontainers**. No SQLite stand-in. Why: RLS, UNIQUE and pgvector only work on Postgres.
- Per route: allowed role works, every other role gets 403, other hotel gets 404/403.
- Use superpowers `test-driven-development`; on a failing test use `systematic-debugging`; before merge use `requesting-code-review`.
