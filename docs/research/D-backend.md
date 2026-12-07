# Research D: Backend

**Plain summary (5 lines)**
1. FastAPI (the Python web framework in plan v2) is current, free (MIT) and now has built-in live updates (SSE). It is a good fit.
2. For the database layer, use SQLAlchemy 2.1 with Alembic (a tool that changes database tables step by step). Both are free (MIT) and were released recently.
3. The job queue (the to-do list that background workers pick up) can live inside Postgres. Procrastinate or PgQueuer do this, and both are MIT. That would remove Redis. Removing Redis is a proposal (P3).
4. Webhooks (messages the PMS sends us) must be checked with a signature and saved once only. The free "Standard Webhooks" spec shows how.
5. For logs, use structlog (free) and plain database tables. Full tracing tools (OpenTelemetry) can wait. That is proposal P16.

Accessed date for every source in this file: **2026-12-07**. Versions were checked on PyPI or GitHub on that date.

## How to read this file

Each claim ends with a source number like [D1] and one label:

| Label | Meaning here |
|---|---|
| **Verified production use** | An independent source shows real use. *No claim in this file reached this level.* |
| **Officially documented capability** | The project's own docs, PyPI page or repo say it. It does not prove real-world use. |
| **Experimental** | Beta, preview or research. |
| **Community** | Community guides, blogs, forums. Useful, but not official. |
| **Own recommendation** | My reasoning. Any change to plan v2 is marked **Proposal — to decide (Pn)**, using the P-numbers from "Housekeeping multi agent platform design.md" in this folder. |
| **Not verified** | I looked and found no evidence. |

GitHub stars are never used as proof.

---

## 1. Versions table (date checked: 2026-12-07)

| Part | Latest stable | Released | Licence | Source | Label |
|---|---|---|---|---|---|
| FastAPI | 0.165.2 | 2026-12-05 | MIT | [D1] | Officially documented capability |
| Pydantic | 2.14.4 | 2026-11-19 | MIT | [D2] | Officially documented capability |
| SQLAlchemy | 2.1.10 | 2026-12-04 | MIT | [D3] | Officially documented capability |
| Alembic | 1.20.1 | 2026-10-22 | MIT | [D4] | Officially documented capability |
| psycopg (Postgres driver) | 3.3.9 | 2026-11-12 | LGPL-3.0 (fine to use unchanged as a library) | [D5] | Officially documented capability |
| asyncpg (Postgres driver) | 0.32.0 | 2026-10-06 | Apache-2.0 | [D6] | Officially documented capability |
| pgvector (Python client) | 0.5.1 | 2026-10-09 | MIT | [D7] | Officially documented capability |
| pgvector (Postgres extension) | v0.8.7 | 2026-10-01 | **Not verified** (GitHub reports "NOASSERTION") | [D8] | Officially documented capability (version only) |
| PostgreSQL | 19.0 (new major); 18.7 (patch) | 2026-11-19; 2026-11-12 | PostgreSQL licence | [D9] | Officially documented capability |
| pytest | 9.2.0 | 2026-10-27 | MIT | [D10] | Officially documented capability |
| sse-starlette | 3.7.1 | 2026-11-22 | BSD-3 | [D11] | Officially documented capability |
| structlog | 26.1.0 | 2026-06-06 | MIT or Apache-2.0 | [D12] | Officially documented capability |
| opentelemetry-sdk | 1.46.1 | 2026-12-04 | Apache-2.0 | [D13] | Officially documented capability |
| opentelemetry-instrumentation-fastapi | 0.67b1 | 2026-12-04 | Apache-2.0 | [D14] | **Experimental** (marked Beta) |
| redis-py | 8.2.0 | 2026-11-23 | MIT | [D15] | Officially documented capability |
| Redis server | 8.12.1 | 2026-12-04 | RSALv2 / SSPLv1 / AGPLv3 (your choice) | [D16] | Officially documented capability |
| Valkey (Redis fork) | 9.2.1 | 2026-11-26 | BSD-3 | [D17] | Officially documented capability |

**Own recommendation:** use **PostgreSQL 18.x**, not 19.0. Version 19.0 is only about 3 weeks old, and pgvector support for it was **Not verified**.

## 2. FastAPI

- FastAPI now documents **Server-Sent Events (SSE)** natively (a one-way stream from server to browser), including resuming after a drop with `Last-Event-ID`. It also documents WebSockets. [D18] **Officially documented capability**.
- **Own recommendation:** use SSE for the live board (plan §8: screens update within 5 seconds). On each change, Postgres `NOTIFY` pings the API, which sends "room 304 changed", and the screen re-fetches that room. `NOTIFY` messages must be under 8000 bytes and are not stored for listeners who are offline [D19], so the screen must re-fetch on reconnect.
- Cloudflare *quick* tunnels (the free, no-account kind) do not support SSE. [D20] **Officially documented capability**. This matters for hosting **Proposal — to decide (P6)**, which uses a *named* tunnel.

### 2.1 zhanymkanov/fastapi-best-practices

A community guide [D21]. **Community** (no date shown on the page; 81 commits). The points useful to us:
- Organise code **by domain** (topic), not by file type. Each module in `src/` has its own `router`, `schemas`, `models`, `service`, plus its own settings and exceptions.
- Use `async` routes only for non-blocking work. Blocking work (for example a sync SDK or a slow file read) goes to a thread pool, or it freezes the whole server.
- Use FastAPI dependencies (small functions FastAPI runs before a route) for validation, such as "does this room exist and belong to this hotel?". Dependencies can be chained and are cached per request.
- `BackgroundTasks` is for small jobs only. Use a real task queue for anything that must survive a crash.
- Set explicit database naming conventions for indexes and keys, so migrations stay predictable.
- Alembic migrations should be static and reversible, with descriptive file names.
- "SQL-first, Pydantic-second": let the database do joins and sums.
- Use an async test client from day one. Override dependencies in tests instead of monkeypatching (swapping code at run time).
- Use Ruff for linting and formatting.

**Own recommendation:** follow this layout. Example modules: `rooms`, `tasks`, `inspections`, `intake`, `approvals`, `events`, `ai_gateway`, `pms`.

### 2.2 fastapi/full-stack-fastapi-template: what to borrow

The official template [D22] (MIT). **Officially documented capability**. No release version is visible on the page.

What it contains (from the README): a FastAPI backend with Pydantic settings, SQLModel and PostgreSQL. JWT login, password hashing and email password recovery. A React + TypeScript + Vite + Tailwind + shadcn/ui frontend with TanStack Query/Router and an auto-generated API client. Pytest and Playwright tests. React Email + Mailpit. Docker Compose, Traefik with automatic HTTPS, GitHub Actions, and deploy to FastAPI Cloud. Whether it uses Alembic was not shown on the page I read: **Not verified**.

| Part | Borrow? (Own recommendation) | Why |
|---|---|---|
| Docker Compose for local dev | Yes | Plan v2 already uses containers. |
| Pydantic settings (config from environment variables) | Yes | One clear place for settings. |
| Pytest setup + auto-generated frontend API client | Yes | Saves time. Keeps front and back in sync. |
| JWT login + password hashing | Yes, simplified | Fits **Proposal — to decide (P4)** (simple built-in login instead of Keycloak). |
| SQLModel | Question it | It wraps SQLAlchemy. Plan v2 and the best-practices guide use SQLAlchemy 2 directly. Mixing both adds confusion. Pick one. |
| Traefik + automatic HTTPS | Skip for the POC | A named Cloudflare Tunnel already gives HTTPS (P6). |
| React Email + Mailpit | Skip | Email is not in the POC scope. |
| FastAPI Cloud deploy | Skip | Not ₹0 by default, and it is not the plan's hosting. |

## 3. SQLAlchemy 2 and Alembic

- SQLAlchemy 2.1.10 and Alembic 1.20.1 are current and MIT. [D3][D4] **Officially documented capability**.
- Feature details (async sessions, typed `Mapped[...]` models) were not re-read from the SQLAlchemy docs in this session: **Not verified here**. They are widely used, but this file does not claim them as checked.
- **Own recommendation:**
  - Write each migration by hand-checking Alembic's auto-generated file. Never edit an old migration.
  - Add database rules as constraints, not only in Python: unique keys for events, a partial unique index for "one open task per room per day", `CHECK` rules for status values, and a `version` column on rooms. See C-multi-agent-design.md §3.
  - Store pgvector columns as `vector(512)` or `vector(768)` (see E-ai.md §5).

## 4. Job queues compared

Plan v2 §6 uses Redis for the queue. The table checks the main Python options.

| Queue | Needs | Latest release | Licence | Maintenance status | Source | Label |
|---|---|---|---|---|---|---|
| **Procrastinate** | Postgres only | 3.12.0, 2026-11-19 | MIT | Active (release within 3 weeks). Uses `SELECT … FOR UPDATE` and `LISTEN`; has retries, periodic tasks and locks; built for async code. | [D23][D24] | Officially documented capability |
| **PgQueuer** | Postgres only | 2.3.1, 2026-12-04 | MIT | Active (release 3 days ago). Uses `FOR UPDATE SKIP LOCKED` + `LISTEN/NOTIFY`, with cron-style tasks and retries. | [D25] | Officially documented capability |
| **Celery** | A broker: Redis or RabbitMQ | 5.7.0, 2026-11-05 | BSD-3 | Active. Large and mature. | [D26] | Officially documented capability |
| **Taskiq** | A broker (several kinds) | 0.13.0, 2026-09-26 | MIT | Active (release about 10 weeks ago). Async-first. | [D27] | Officially documented capability |
| **Dramatiq** | RabbitMQ or Redis | 2.2.1, 2026-09-02 | **LGPL-3.0** (README says LGPL; repo has LGPL and GPL licence files) | Active (release about 3 months ago). | [D28][D29] | Officially documented capability |
| **arq** | Redis | 0.28.0, 2026-04-16 | MIT | **Maintenance only.** The project says: "arq is in maintenance only mode" (issue #510). | [D30][D31] | Officially documented capability |
| RQ (extra) | Redis | 3.0.1, 2026-11-28 | BSD-2 | Active. | [D32] | Officially documented capability |
| pgmq (extra) | A Postgres extension | 1.13.2, 2026-11-18 | Python client Apache-2.0 | Active. It is a message queue, not a task runner: you write the worker loop. | [D33] | Officially documented capability |

"Maintenance status" here means only "date of the latest release" plus anything the project says about itself. No independent production reports were collected for any of these: **Verified production use = Not verified** for all.

**Own recommendation:**
- **Proposal — to decide (P3): drop Redis for the POC.** Use **Procrastinate** (mature task API with locks) or **PgQueuer** (very recent, built-in cron) on the same Postgres. Both are MIT.
- Why: the outbox event and the new job can be saved in **one transaction** (all-or-nothing write). A Redis queue cannot be part of a Postgres transaction, so an event could be saved without its job, or the other way round.
- It also saves memory on a laptop with about 5 GiB free, and removes one container.
- Avoid arq (maintenance only). Avoid Dramatiq unless the LGPL licence is checked by the owner.
- If a cache is ever needed, use **Valkey** (BSD-3) rather than Redis 8 (AGPL/SSPL/RSAL).
- Bring Redis/Valkey back only with many hotels and thousands of jobs per second. That is not the POC.

## 5. Idempotent webhooks

**Standard Webhooks** is an open spec for sending and checking webhooks. [D34][D35] **Officially documented capability** (spec document; who adopts it was not checked).
- Each message has three headers: `webhook-id` (the **same** on every retry of one message), `webhook-timestamp` (Unix seconds) and `webhook-signature`.
- Version 1 signature: HMAC-SHA256 (a keyed fingerprint) over `id.timestamp.body`, in base64, using the shared secret (the part after `whsec_`). Version "v2a" uses ed25519 (public/private keys).
- Check the signature over the **exact raw bytes** received, before parsing JSON. Compare in constant time (so attackers cannot learn from timing).
- The signature header may hold several signatures. That lets you change ("rotate") the secret without downtime.
- Reject messages whose timestamp is outside "some allowable tolerance". The spec gives no fixed number. **Own recommendation:** 5 minutes.
- Use `webhook-id` as the idempotency key (the "seen this before?" key).
- Senders retry with growing waits plus jitter, over days. A `410 Gone` reply tells the sender to stop. The spec suggests a 15–30 second timeout.
- Reference libraries exist in many languages. Their licence: **Not verified**.

**Stripe** (for comparison): idempotency keys up to 255 characters, kept at least 24 hours, error if the same key comes with different data. [D36] **Officially documented capability**.

**Own recommendation (how our webhook endpoint should work):**
1. Read the raw body. Check the signature and timestamp. If either fails, reply `401` and log it.
2. Insert into `pms_events` with `UNIQUE(hotel_id, pms_source, external_event_id)` and `ON CONFLICT DO NOTHING`.
3. In the same transaction, add an outbox row / job.
4. Reply `200` fast (well under 15 seconds). Do the real work in the worker, never in the request.
5. A duplicate reply is still `200`, so the PMS stops retrying.
6. Different PMSs sign messages differently. Apaleo (P7) and others need their own check. Their exact signing method: **Not verified** in this file.

## 6. Structured logging and OpenTelemetry basics

**Terms:** *structured logging* = each log line is data with named fields (`hotel_id=1 room=304 event=checkout`), not free text. *OpenTelemetry (OTel)* = a free standard for "traces" (the path of one request through many parts) and metrics.

- **structlog** 26.1.0 (MIT or Apache-2.0) writes structured logs, for example as JSON. [D12] **Officially documented capability**.
- **opentelemetry-sdk** 1.46.1 is stable (Apache-2.0). [D13] **Officially documented capability**.
- The FastAPI auto-instrumentation package is still **Beta**. Its page says it "may not be stable for production use". [D14] **Experimental**.
- OTel's rules for naming AI calls ("GenAI semantic conventions") are at "Development" status, so they may still change. [D37] **Experimental**.
- AI tracing tools: Langfuse is MIT except its `ee` (enterprise) folders [D38]. Arize Phoenix uses the Elastic License 2.0, which is not an open-source licence [D39]. **Officially documented capability**.

**Own recommendation:**
- **Proposal — to decide (P16):** for the POC, use structlog (JSON lines) plus database tables: `agent_runs` (already in plan v2), `ai_calls` (model, prompt version, input hash, tokens, seconds, cost, result) and an append-only `audit_log`. These already answer "who did what and why" (plan rule 4) with no extra server.
- Put `request_id`, `hotel_id`, `event_id` and `causation_id` on every log line.
- Add OTel later, when there is more than one service to trace.

## Sources

| # | Title | URL | Accessed |
|---|---|---|---|
| D1 | PyPI, fastapi | https://pypi.org/project/fastapi/ | 2026-12-07 |
| D2 | PyPI, pydantic | https://pypi.org/project/pydantic/ | 2026-12-07 |
| D3 | PyPI, SQLAlchemy | https://pypi.org/project/SQLAlchemy/ | 2026-12-07 |
| D4 | PyPI, alembic | https://pypi.org/project/alembic/ | 2026-12-07 |
| D5 | PyPI, psycopg | https://pypi.org/project/psycopg/ | 2026-12-07 |
| D6 | PyPI, asyncpg | https://pypi.org/project/asyncpg/ | 2026-12-07 |
| D7 | PyPI, pgvector | https://pypi.org/project/pgvector/ | 2026-12-07 |
| D8 | pgvector releases feed | https://github.com/pgvector/pgvector/releases.atom | 2026-12-07 |
| D9 | PostgreSQL versions feed | https://www.postgresql.org/versions.rss | 2026-12-07 |
| D10 | PyPI, pytest | https://pypi.org/project/pytest/ | 2026-12-07 |
| D11 | PyPI, sse-starlette | https://pypi.org/project/sse-starlette/ | 2026-12-07 |
| D12 | PyPI, structlog | https://pypi.org/project/structlog/ | 2026-12-07 |
| D13 | PyPI, opentelemetry-sdk | https://pypi.org/project/opentelemetry-sdk/ | 2026-12-07 |
| D14 | PyPI, opentelemetry-instrumentation-fastapi | https://pypi.org/project/opentelemetry-instrumentation-fastapi/ | 2026-12-07 |
| D15 | PyPI, redis | https://pypi.org/project/redis/ | 2026-12-07 |
| D16 | Redis releases feed; Redis licences page | https://github.com/redis/redis/releases.atom ; https://redis.io/legal/licenses/ | 2026-12-07 |
| D17 | Valkey releases feed; COPYING | https://github.com/valkey-io/valkey/releases.atom ; https://raw.githubusercontent.com/valkey-io/valkey/unstable/COPYING | 2026-12-07 |
| D18 | FastAPI docs, Server-Sent Events | https://fastapi.tiangolo.com/tutorial/server-sent-events/ | 2026-12-07 |
| D19 | PostgreSQL docs, NOTIFY | https://www.postgresql.org/docs/current/sql-notify.html | 2026-12-07 |
| D20 | Cloudflare docs, Quick tunnels (TryCloudflare) | https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/ | 2026-12-07 |
| D21 | zhanymkanov/fastapi-best-practices | https://github.com/zhanymkanov/fastapi-best-practices | 2026-12-07 |
| D22 | fastapi/full-stack-fastapi-template | https://github.com/fastapi/full-stack-fastapi-template | 2026-12-07 |
| D23 | PyPI, procrastinate | https://pypi.org/project/procrastinate/ | 2026-12-07 |
| D24 | Procrastinate docs, Discussions | https://procrastinate.readthedocs.io/en/stable/discussions.html | 2026-12-07 |
| D25 | PyPI, pgqueuer | https://pypi.org/project/pgqueuer/ | 2026-12-07 |
| D26 | PyPI, celery | https://pypi.org/project/celery/ | 2026-12-07 |
| D27 | PyPI, taskiq | https://pypi.org/project/taskiq/ | 2026-12-07 |
| D28 | PyPI, dramatiq | https://pypi.org/project/dramatiq/ | 2026-12-07 |
| D29 | Bogdanp/dramatiq (GitHub) | https://github.com/Bogdanp/dramatiq | 2026-12-07 |
| D30 | PyPI, arq | https://pypi.org/project/arq/ | 2026-12-07 |
| D31 | python-arq/arq issue #510 | https://github.com/python-arq/arq/issues/510 | 2026-12-07 |
| D32 | PyPI, rq | https://pypi.org/project/rq/ | 2026-12-07 |
| D33 | pgmq releases feed; PyPI pgmq | https://github.com/pgmq/pgmq/releases.atom ; https://pypi.org/project/pgmq/ | 2026-12-07 |
| D34 | Standard Webhooks spec | https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md | 2026-12-07 |
| D35 | Standard Webhooks site | https://www.standardwebhooks.com/ | 2026-12-07 |
| D36 | Stripe API docs, Idempotent requests | https://docs.stripe.com/api/idempotent_requests | 2026-12-07 |
| D37 | OpenTelemetry, GenAI semantic conventions | https://opentelemetry.io/docs/specs/semconv/gen-ai/ | 2026-12-07 |
| D38 | Langfuse (GitHub); licence key page | https://github.com/langfuse/langfuse ; https://langfuse.com/self-hosting/license-key | 2026-12-07 |
| D39 | Arize Phoenix (GitHub) | https://github.com/Arize-ai/phoenix | 2026-12-07 |

## Open questions / plan issues found

1. **Redis in plan v2 §6** may not be needed. The queue and live updates can use Postgres (P3). Owner to decide.
2. **SQLModel or plain SQLAlchemy 2?** The official template uses SQLModel. The plan and the best-practices guide point to SQLAlchemy. Pick one before Phase 1. (Own recommendation: plain SQLAlchemy 2.)
3. **Webhook signing per PMS** is not in the plan. Each PMS adapter must say how it checks signatures and which field is the unique event id. Apaleo's method: Not verified (P7).
4. **Timestamp tolerance** for webhooks is not set anywhere. Suggest 5 minutes. Also linked to PI-05 (which clock wins for offline clashes).
5. **pgvector licence** and **pgvector on PostgreSQL 19**: Not verified. Recommend PostgreSQL 18.x for now.
6. **OTel FastAPI auto-instrumentation is Beta.** If the plan's "everything is traceable" rule means OTel, it relies on a Beta package. P16 suggests database tables instead.
7. **Dramatiq licence** (LGPL-3.0) and **psycopg licence** (LGPL-3.0) are fine for normal use as unchanged libraries, but the owner may want a legal check before selling a product. Not verified as legal advice.
