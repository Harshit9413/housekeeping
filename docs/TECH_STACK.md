# Tech Stack

Date: 2026-12-07. Versions checked on 2026-12-07 (docs/RESEARCH_SUMMARY.md §7; details in docs/research/D-backend.md and F-frontend.md).
Library docs come from official pages, PyPI and npm (D-002).
The plan's stack (plan §6, MASTER_PROMPT §9) is itself a **proposal**. Items still open say so.

## 1. Backend (server side)

| Part | Choice | Version | Note |
|---|---|---|---|
| Language | Python | — | |
| Web API | FastAPI | 0.165.2 | |
| Database layer | SQLAlchemy (plain, not SQLModel) | 2.1.10 | X8 accepted (D-006) |
| Database changes | Alembic | 1.20.1 | |
| Data checks | Pydantic | 2.14.4 | |
| App logs | structlog (JSON lines on stdout) | 26.1.0 | Licence MIT OR Apache-2.0. Checked on PyPI 2026-12-08 (P1-T08) |
| Database | PostgreSQL | 18.x | 19.0 is new; pgvector support on 19 is unknown |
| Search by meaning | pgvector | 0.8.7 | For #11 Lost and Found |
| Password/PIN storage | Argon2id via argon2-cffi — **accepted in P1-T05** | 25.1.0 | Settings t=2, m=19456 KiB (19 MiB), p=1 (OWASP, research I). Licences: argon2-cffi MIT, argon2-cffi-bindings 26.2.0 MIT, cffi 2.1.1 MIT-0, pycparser 3.12 BSD-3. Checked on PyPI 2026-12-08. Plus a lock after 5 wrong PINs (PERMISSIONS §4.4) |
| Photo clean-up | Pillow ImageOps (re-save the image) | — | Removes location data (EXIF) |
| Live updates | SSE (one-way live messages) with cookie login — **accepted (PI-24, D-007)** | — | Plan §6 says "WebSocket or SSE"; owner chose SSE (D-007). SSE is research F/I's advice. The browser's SSE tool cannot send a login header |

## 2. Frontend (screens)

| Part | Choice | Note |
|---|---|---|
| Web app and phone app | React + TypeScript + Vite + Tailwind | MASTER_PROMPT §9 |
| Translations | i18next | Every screen string in translation files |
| Phone app offline | vite-plugin-pwa (MIT) + Dexie (Apache-2.0) | PWA = a website that installs like an app |
| Touch targets | At least 48 dp | Big buttons |

Frontend versions, pinned exactly in web/package.json. Checked on npm on 2026-12-09 (P1-T09; sources in docs/research/P1-T09-web-skeleton.md):

| Package | Version | Note |
|---|---|---|
| react, react-dom | 19.3.1 | |
| typescript | 7.0.2 | The version the official Vite react-ts template pins (~7.0.2). The project build (`npm run build` = tsc + vite) passes with it |
| vite | 8.4.2 | |
| @vitejs/plugin-react | 6.3.1 | |
| tailwindcss, @tailwindcss/vite | 4.3.5 | Needs Chrome 111 or newer |
| i18next | 27.2.11 | |
| react-i18next | 18.0.3 | |
| vite-plugin-pwa | 2.0.0 | MIT. npm audit: 4 moderate findings in build-time packages (ISS-004) |
| workbox-window | 7.4.1 | Update bar ("New version — Reload / Later") |
| @types/react / @types/react-dom | 19.3.3 / 19.3.0 | |

## 3. AI

| Part | Choice | Note |
|---|---|---|
| AI gateway | Our own module | Model choice, per-hotel limits, cost log, fake mode |
| Provider | **Open — X2** | Plan §10 decision 4 is open and names no provider. MASTER_PROMPT §9 (TECH_STACK default proposal): "AI gateway with an Anthropic adapter first". Research E / P5: local model. A local model is blocked by D-005. Owner decides. |
| Speech-to-text (if P14) | whisper.cpp; Vosk for Hindi | Proposal — to decide |
| People-in-photo check (if P13) | MediaPipe or RF-DETR (not YOLO) | Proposal — to decide (PI-11) |

## 4. Jobs, queue and cache

| Part | Choice | Note |
|---|---|---|
| Queue / cache / live updates | **PostgreSQL — X1 closed (D-023)** | Plan §6 said Redis. Owner chose Postgres, no library (research D / P3, docs/research/P2-T05-job-queue.md). Jobs table + `FOR UPDATE SKIP LOCKED`; no queue container. Live updates: not decided yet. |
| Postgres queue (if P3) | Procrastinate 3.12.0 (MIT) or PgQueuer 2.3.1 (MIT) | Not chosen (D-023): own small jobs table instead |
| Cache (if ever needed) | Valkey (BSD-3) | Not Redis 8 (see avoid list) |

## 5. PMS, files, running

| Part | Choice | Note |
|---|---|---|
| PMS | Mock PMS in the POC | Plan §9 |
| First real PMS sandbox (if P7) | Apaleo | Proposal — to decide (plan §10 decision 3) |
| File storage | S3-style interface, local disk in the POC | Database keeps only a link |
| Running everything | Docker Compose | |
| Logs | Structured logging, personal data masked | |
| Tracing | Our own tables: agent_runs, ai_calls, audit_log | X7 accepted (D-006) |
| Hosting | **Open** | Plan §10 decision 9 |

## 6. Tests and checks

| Part | Choice |
|---|---|
| Backend tests | pytest 9.2.0 + testcontainers (real Postgres). Test client: httpx2 2.18.1 (BSD-3, from the Pydantic team; Starlette 1.10 asks for it instead of httpx). Checked on PyPI 2026-12-08. |
| Browser tests | Playwright, in `tests/e2e/` (X4 accepted), offline tests with `setOffline` |
| Security scanners | Bandit, pip-audit, npm audit, gitleaks, Trivy, ZAP |

## 7. Avoid list (RESEARCH_SUMMARY §2)

| Avoid | Why |
|---|---|
| AGPL code: Ultralytics YOLO, OCA hotel modules, HotelDruid, Atlas CMMS, Frappe | AGPL can force us to share all our code. Ideas only. |
| Redis 8 | Licence is RSAL/SSPL/AGPL. Use Valkey (BSD-3) if a cache is needed. |
| arq | Maintenance only. |
| OHIP (Oracle) as the first PMS | Costs money even in its test system. |
| Browser SpeechRecognition | Sends audio to Google or Apple. |
| Free cloud AI tiers with real data | They may use the data. Fake data only. |
| promptfoo | Bought by OpenAI; terms unclear. |
| GPS tracking of staff, hidden scores, automatic punishment | Unions and laws push back. |
| Trusting a "skipped" test | A skipped test counts as a bug. |

## 8. Law

- India DPDP Rules (privacy law) notified 14 Nov 2025; fully in force about May 2027.

## 9. Still unknown (RESEARCH_SUMMARY §3)

Local AI photo quality; Hindi support; A-Q1 (book author); Apaleo webhook signing; Cloudbeds "inspected" (B-Q12); pgvector on PostgreSQL 19; TypeScript 7 (pinned 7.0.2 as the Vite template does, build passes — P1-T09; watch for tool problems); Indian law details; Kamra PMS maturity.
