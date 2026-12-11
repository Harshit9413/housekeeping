# Architecture

Date: 2026-12-07. Written in easy words.

**Source:** docs/PROJECT_PLAN.md §5 and §6 (the plan calls its §6 a proposal), MASTER_PROMPT §9, research B, C, D, I, and D-006.
Open items say **Open** or **Proposal — to decide**.

## 1. The parts

| Part | What it does |
|---|---|
| Web app (dashboard) | For Manager, Supervisor, Front Desk, Admin. Talks only to the API. |
| Phone PWA | For cleaners and maintenance. Works offline. PWA = a website that installs like an app. Talks only to the API. |
| API (FastAPI backend) | The one door for all screens. Checks login and role. |
| Orchestrator | Plain code that runs the flow. Reads events, starts agents. The only one that starts agents. |
| 12 agents | Each does one job (list below). Code first; AI only for photos, voice and text. |
| AI gateway | One door to the AI: model choice, per-hotel limits, cost log, fake mode for tests. Provider is **Open (X2)**. |
| PMS adapter | One per PMS. Turns PMS messages into our standard events (IN). Sends conditions back with retries (OUT). |
| Mock PMS | A fake PMS for the POC and tests: buttons, scenarios, failure switches (research B §5). |
| PostgreSQL + RLS | The database. `hotel_id` on every row. RLS keeps hotels apart (§4). pgvector for search by meaning. |
| File storage interface | S3-style. Local disk in the POC. The database keeps only a link. Photos are resized and location data removed. |
| Queue / cache / live updates | **PostgreSQL (D-023, X1 closed)**: jobs table, no Redis. Live updates not decided yet. |
| Monitoring | Logs and our own trace tables (§5). |

### The 12 agents (plan §5)

| # | Agent | Kind |
|---|---|---|
| 1 | Room Assignment | Code |
| 2 | Cleaning Priority | Code (optional AI for guest notes). Never plans a DND or Refused room. |
| 3 | Room Inspection | Photo AI + code. Pass / Fail / Needs review |
| 4 | Room Readiness | Code only. The only one that marks a room ready. |
| 5 | Damage Reporting and Triage | Photo AI + text AI. Guest charge drafts (person approves). Name is Open (plan §10 decision 1). |
| 6 | Maintenance Coordination | Code (optional AI). Can ask for a room block. |
| 7 | Linen Inventory | Code |
| 8 | Cleaning Supplies | Code |
| 9 | Laundry Management | Code |
| 10 | Staff Performance | Code; optional AI summary |
| 11 | Lost and Found | Embeddings (pgvector) or text AI for matching + code. Which one: **Proposal — to decide PI-13** |
| 12 | Housekeeping Analytics | Code (SQL); optional AI text |

Rules (plan §5): one input, one output; an agent changes only its own data; every run is logged (masked) with time, model, tokens and cost; the same event twice never causes double work; below the confidence threshold **or** when a code rule fires, the answer is "Needs review" (X6).

## 2. Big picture

```mermaid
flowchart LR
    subgraph Screens
        W[Web app]
        P[Phone PWA]
    end
    W --> API
    P --> API
    API --> DB[(PostgreSQL + RLS + pgvector)]
    API --> FS[File storage - local disk]
    API --> O[Orchestrator]
    O --> Q[Queue - Postgres jobs table D-023]
    Q --> AG[12 agents]
    AG --> GW[AI gateway - provider Open X2]
    AG --> DB
    PMSA[PMS adapter] --> O
    MOCK[Mock PMS or real PMS] -- webhook + catch-up poll --> PMSA
    O -- outbox --> PMSA
    PMSA -- write-back with retries --> MOCK
    API -- live updates - SSE, D-007 --> W
    API -- live updates - SSE, D-007 --> P
```

## 3. Main flow: PMS checkout → "ready" in the PMS (plan §5, MASTER_PROMPT §9)

All 13 flows, step by step: [FLOWS.md](FLOWS.md) (this one is F1). Which design, task, code and test covers each plan line: [TRACEABILITY.md](TRACEABILITY.md).

```mermaid
flowchart TD
    A[PMS: guest checks out] -->|webhook| B[PMS adapter]
    B -->|pms.checkout| C[Orchestrator]
    C -->|room → Dirty| C
    C --> D[#2 Cleaning Priority]
    D --> E[#1 Room Assignment]
    E -->|task_assigned| F[Cleaner phone]
    F -->|cleaning_started, cleaning_done| C
    C --> G[#3 Room Inspection]
    G -->|inspection_failed| H[Rework task]
    H --> E
    G -->|inspection_passed| I[#4 Room Readiness: R1–R6]
    I -->|not ready: list failed rules| J[Board shows why]
    I -->|room_ready| K[Outbox]
    K --> L[PMS adapter write-back with retries]
    L --> M[PMS shows Clean or Inspected]
    K --> N[All screens update - under 5 s]
```

Safety parts of this flow (research B):
- Webhooks plus a catch-up poll every few minutes, because webhooks can be lost or out of order.
- Each PMS event ID is stored; duplicates are skipped; older news is dropped by PMS time (B-Q5).
- Webhook order (research D; docs/AGENT_CONTRACTS.md §5.1):
  1. Check the signature. Bad → `401`.
  2. Save the PMS event with `INSERT … ON CONFLICT DO NOTHING` (a duplicate is skipped).
  3. In the **same transaction**, add the outbox row.
  4. Answer `200`. A duplicate also gets `200`. The real work runs after this (Mews wants a reply within 5 s).
- Write-back goes through the outbox (same database step as the change). After the last failure it goes to a "failed" list the supervisor sees.

## 4. Hotel walls (keeping hotels apart)

- Every row has `hotel_id`.
- **RLS** (row-level security = the database itself hides other hotels' rows) is on for every hotel table.
- The app logs in to the database as a **normal user that does not own the tables**. RLS does not apply to the table owner, so this is required (PostgreSQL docs; research D, I).
- Each request sets the current hotel; RLS rules use it.
- Test: each hotel-wall test makes its own throwaway second hotel, so tests prove one hotel cannot see the other. The demo seed has 1 hotel (Hotel B removed, D-032).

## 5. Tracing (X7 accepted)

For the POC we trace in our own tables, not OpenTelemetry:

| Table | What it keeps |
|---|---|
| `agent_runs` | Each agent run: agent, input ID, result or error, time taken |
| `ai_calls` | Each AI call: model, tokens, cost, time (personal data masked) |
| `audit_log` | Who or what changed what, when and why |
| `room_status_history` | Each room condition change, with who and why (PI-02) |

## 6. Other rules

- All times stored in UTC; shown in the hotel's time zone.
- Every screen string lives in translation files. Second language is Open (plan §10 decision 6).
- Photos: rooms only, never people; kept 90 days by default; ID images never stored.
- Login: email + password on the web; PIN + name picker on shared phones. Passwords and PINs are hashed (plan §8). Argon2id is **Proposal — to decide** (research I, OWASP).
- Live updates: plan §6 says "WebSocket or SSE". SSE with cookie login — **accepted (PI-24, D-007)** (research F, I).
- Targets: screens update in under 5 seconds; the AI photo check answers in under 30 seconds.
- POC: 1 demo hotel (50 rooms, 3 floors) and a mock PMS. The wall tests make their own second hotel (D-032).

## 7. Open points

X2 (AI provider), plan §10 decisions 1–9 (incl. photo storage and hosting), PI-13 (Lost and Found matching), Argon2id (research I), P1 (merge agents into modules — not decided; the plan's 12 agents stand).

## 8. Code folders (TR-P1, built in P1-T01)

| Folder or file | What lives there | Added in |
|---|---|---|
| `api/` | FastAPI app (the web API). | P1-T01 (empty), P1-T03 |
| `worker/` | Background worker: Orchestrator, agents, PMS adapter, AI gateway (later phases). | P1-T01 (empty) |
| `db/` | Database models and Alembic migrations (`db/migrations/`). | P1-T04 |
| `web/` | Next.js (React) app, every page (D-029) (own `package.json` and `Dockerfile`). | P1-T01 (empty), P1-T09 |
| `tests/` | pytest tests (backend). | P1-T01 |
| `tests/e2e/` | Playwright tests (X4). | P1-T01 (empty), P1-T12 |
| `pyproject.toml`, `uv.lock` | One Python project for api, worker and db (uv). | P1-T02 |
| `Dockerfile` | One Python image; api and worker run it with different commands. | P1-T02 |
| `docker-compose.yml` | Services db (PostgreSQL 18 + pgvector, no host port), api (127.0.0.1:8000), worker (runs jobs from the jobs table, D-023), web (127.0.0.1:5173). No queue container (D-008). | P1-T02 |
| `.env.example` | Fake example settings with a comment per line. `make up` copies it to `.env` if `.env` is missing. | P1-T02 |
| `Makefile` | Thin targets: `up`, `down`, `test`, `seed`. | P1-T10 |
| `Makefile` `check`, `scripts/check.sh` | All real checks in one go (phase files + pytest; `--build` adds `docker compose build`, which needs HK_APP_PASSWORD in .env). Lint, format and typecheck show NOT AVAILABLE. | QA Army setup |
| `.claude/agents/`, `.claude/skills/qa-army/` | Project agents and the QA Army skill (section 9). | QA Army setup |

The folders inside `api/` and `worker/` (for example `api/routers/`, `worker/agents/`) are made when the first file needs them. Their planned names are in [TRACEABILITY.md](TRACEABILITY.md).

## 9. Quality checks: the QA Army (CLAUDE.md, .claude/skills/qa-army)

This is how changes are checked, not part of the running app. After every change, 8 check teams look at the work on their own and mark PASS / FAIL / BLOCKED / N/A with real command output.

| # | Team | Agent | Main command or source |
|---|---|---|---|
| 1 | Functional | qa-verifier, senior-qa-tester | acceptance criteria in docs/phases/phase-N.md, docs/TEST_PLAN.md |
| 2 | Regression | qa-verifier | `make check` before vs after |
| 3 | Security | security-reviewer | hotel walls (section 4), docs/PERMISSIONS.md |
| 4 | API | senior-qa-tester | docs/API_SPEC.md (§1.1 error shape) |
| 5 | Database | database-reviewer | tests/test_migrations.py (up/down/up), tests/test_rls.py |
| 6 | Performance | senior-qa-tester | real measurements only |
| 7 | Code quality | lead-reviewer | lint, format, typecheck: NOT AVAILABLE today |
| 8 | Integration | qa-verifier | `scripts/check.sh --build`, `make up` + `/api/v1/health` |

Screens add ui-accessibility-reviewer (WCAG 2.2 AA). Failures go to error-investigator, who records them in docs/ISSUES.md and docs/investigations/.
