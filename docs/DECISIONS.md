# Decisions

Small decisions made by the team. Big ones go to the owner first.

## D-001 — Project folder
- **Context:** The master prompt does not name a folder.
- **Options:** home folder; ~/projects/housekeeping-platform.
- **Choice:** ~/projects/housekeeping-platform (a new git repo).
- **Why:** Kept apart from other projects.
- **Date:** 2026-12-07

## D-002 — context7 is missing
- **Context:** The master prompt says to look up library docs with context7. It is not installed, and the owner chose not to let me install plugins.
- **Options:** wait for it; use official docs, PyPI and npm on the web.
- **Choice:** Use official docs, PyPI and npm pages on the web. Record the version and the date checked.
- **Why:** Same goal (no library calls from memory). Does not block Phase 0.
- **Date:** 2026-12-07

## D-003 — How the project sub-agents run in this session
- **Context:** New files in .claude/agents/ load only when a new Claude Code session starts in the project folder.
- **Options:** restart now; use general-purpose helpers told to follow the agent file.
- **Choice:** In this session, general-purpose helpers follow the matching .claude/agents/<name>.md file. From the next session, the real project agents are used.
- **Why:** No need to stop the work.
- **Date:** 2026-12-07

## D-004 — Sub-agents, not agent teams
- **Context:** Agent teams are experimental and cost more. The master prompt says default to sub-agents.
- **Choice:** Sub-agents.
- **Date:** 2026-12-07

## D-005 — No Ollama install, no speed test
- **Context:** I asked if I should install Ollama (a tool that runs AI models on the laptop) and test how fast it is.
- **Choice:** Owner said no. Do not install it. Do not run a speed test. This step is removed from the plan.
- **Note:** Local AI models can still appear in research as options. Nothing asks the owner to install or test them.
- **Date:** 2026-12-07

## D-006 — Owner accepts the research summary's suggestions
- **Context:** docs/RESEARCH_SUMMARY.md §5 and §6 listed overlaps and conflicts with proposals. Owner said: "follow the summary's suggestions, start step 2 and 4".
- **Choice (accepted):**
  - O1: The lead writes the first CLAUDE.md; docs-writer keeps it current.
  - O2: ai-engineer builds and scores the 50-photo test; qa-engineer checks the result and reports it.
  - O3: lead-reviewer, security-reviewer and qa-engineer can each block a phase; project-manager records it; the owner has the final say.
  - O4: architect writes the PMS adapter contract (in docs/AGENT_CONTRACTS.md); backend-engineer writes the code.
  - O5: PI-05 and P10 are merged into one offline clash rule (in docs/ROOM_STATES.md).
  - X3: seed data has 2 hotels (to test that hotels cannot see each other).
  - X4: browser tests live in `tests/e2e/`, set in the Playwright config.
  - X5: PMS write-back sends all 6 conditions where the PMS supports them (plan §6 lists 4; plan §4 lists 6).
  - X6: "Needs review" = AI score below the threshold **or** a fixed code rule fires.
  - X7: tracing uses our own tables (agent_runs, ai_calls, audit_log), not OpenTelemetry, for the POC.
  - X8: plain SQLAlchemy 2, not SQLModel.
  - X10: "Pickup" has one meaning, written in docs/ROOM_STATES.md.
  - The summary's §1 "copy" list and §2 "avoid" list are the direction for the build.
- **Still open (owner decides):** X1 Redis or Postgres queue; X2 AI provider (Anthropic or local model; a local model is blocked by D-005); X9 book author (A-Q1); the 9 open decisions in plan §10; PI-01…PI-17; P1–P17 in the big report.
- **Note:** docs/PROJECT_PLAN.md is not edited. Where it differs from this decision, this decision wins.
- **Date:** 2026-12-07

## D-007 — Owner accepts the suggested answers for PI-18 … PI-26
- **Context:** The re-check on 2026-12-08 found 9 more gaps (PI-18 … PI-26 in docs/PLAN_ISSUES.md). Each had a suggested answer. Owner said: "approved. Also, use your suggested answers for PI-18 to PI-26. Please document all nine decisions before implementation."
- **Choice (accepted):**
  - PI-18: The Orchestrator sets **Clean** (cleaning finished) and **Inspected** (inspection passed). These are not "ready". Only agent #4 sets **Ready**. Our system writes Clean, Inspected, Out of order / Out of service and Ready back to the PMS.
    - **Dirty note:** the accepted text does not name Dirty. X5 (D-006) still holds: all 6 conditions are sent where the PMS supports them. So a Dirty that our system sets itself (rework, repair done) is also written back where the PMS supports it. The owner can change this.
  - PI-19: Front Desk can create a found-item record (a guest reports it at the desk) and ask for a return. A Manager approves the return (plan §1 rule 2).
  - PI-20: Two-person approval: if the hotel has only one Manager, the Owner/Admin is the second person. If there is no second person, the action waits.
  - PI-21: After a failed inspection, the same task goes back to the same cleaner as "rework", with the failed items listed. The supervisor may give it to someone else.
  - PI-22: A room block carries a reason. A repair that stops the room being sold → Out of order. A short block (for example a deep clean or a small fix) → Out of service.
  - PI-23: Before Phase 4 runs the 50-photo AI check, ask the owner for clear approval. Until then, tests use only the fake AI gateway (D-005).
  - PI-24: Live screen updates use SSE (server-sent events: the server pushes updates one way). API-P10.
  - PI-25: PIN reset is in the POC. Manager, Supervisor and Admin can reset a PIN (screen S-06).
  - PI-26: Admin creates the Ready rule set (R1–R6). The Manager changes the values for their own hotel. PM-P5.
- **Still open:** PI-01 … PI-17 and the items in D-006 "Still open".
- **Note:** docs/PROJECT_PLAN.md is not edited. Where it differs from this decision, this decision wins.
- **Date:** 2026-12-08

## D-008 — No queue container in Phase 1 (X1 stays open)
- **Context:** P1-T02 says "queue store (Redis or Postgres — X1 open)". X1 is not decided. Phase 1 has no background jobs, so nothing needs a queue yet. Research D (P3) suggests Postgres as the queue (Procrastinate or PgQueuer, both MIT); Valkey (BSD-3) only if a cache is ever needed.
- **Options:** (a) add a Valkey container now; (b) add no queue container and keep the worker as an idle stub until X1 is decided.
- **Choice:** (b). Docker Compose has db, api, worker and web. The worker only logs "idle". Never Redis 8, never arq (TECH_STACK §7).
- **Why:** Nothing in Phase 1 uses a queue. Adding a container we may drop later is wasted work. This is easy to undo: one more service in docker-compose.yml.
- **Owner:** asked in the Phase 1 Simple Report to decide X1 before Phase 2 needs a queue.
- **Date:** 2026-12-08

## D-009 — One login email across all hotels
- **Context:** P1-T04 makes the users table. DATA_MODEL §3.1 lists `email (web only)` but does not say if the same email can log in at two hotels. The login screen asks only for email and password, not for a hotel.
- **Options:** (a) email unique inside one hotel; (b) email unique across all hotels, letter case ignored.
- **Choice:** (b). A unique index on `lower(email)` across the whole users table (`uq_users_email_lower`). Empty emails (phone-only users) are allowed many times.
- **Why:** With (a), one email could match two users, and the login would not know which hotel to open. Ignoring case stops "Ann@x" and "ann@x" being two people. Easy to undo: one migration drops the index.
- **Date:** 2026-12-08

## D-010 — How login works in Phase 1 (P1-T05)
- **Context:** P1-T05 builds login. The docs fix the big rules: cookie that is HttpOnly + Secure + SameSite (PERMISSIONS §4.1), Argon2id with 19 MiB / 2 / 1 (§4.3), 5 wrong PINs → 5-minute lock (§4.4, PM-P4), PIN reset by Manager / Supervisor / Admin (PI-25, D-007). They leave the small parts open.
- **Options and choices (each one a Proposal — to decide, easy to change later):**
  - **Session:** a signed cookie `hk_session` (user id + end time + HMAC signature, a check value made with a secret key). No session table. Lasts **12 hours**. Known limit: logout deletes the cookie in that browser only; a stolen cookie works until it ends. A session table can be added later.
  - **Cross-site attack guard (CSRF):** `SameSite=Strict`, so other sites cannot send our cookie. No extra token for now.
  - **Secret key:** `SESSION_SECRET` from the environment (.env.example has a fake one). If it is missing, the API makes a random one at start and logs a warning; then everyone is logged out on restart.
  - **Phone tied to a hotel (PM-P3):** the phone sends `hotel=<id>` and `device=<id>` to `GET /auth/pin-users`. The device id is a random id the phone keeps. Known limit: anyone who knows a hotel id can see that hotel's first names (no PINs). A proper device sign-up comes later.
  - **PIN lock per device (PM-P4):** a device is locked when it had 5 wrong PINs in the last 5 minutes (counted from `audit_log` rows `pin_failed`). Per person: `failed_pin_count` and `locked_until` on users.
  - **PIN size:** 4 to 6 digits (research I).
  - **Language in `/auth/me`:** from the hotel's settings (`language`), default `en`. The users table has no language column.
  - **Web login:** wrong password → 401, same answer for an unknown email. No lock or rate limit on web login yet (later hardening phase).
- **Why:** Smallest build that meets the written rules. Each choice can be changed without a data migration.
- **Note for P1-T06:** with row-level security, the login lookup runs before the hotel is known, so it will need a safe way around RLS (for example a small database function).
- **Date:** 2026-12-08

## D-011 — How the hotel walls are built (P1-T06)
- **Context:** P1-T06 adds row-level security (RLS, the database hides other hotels' rows). DATA_MODEL §6 fixes the big rules: two logins `hk_owner` / `hk_app`, ENABLE + FORCE on every hotel table, one policy on `hotel_id`, `SET LOCAL app.hotel_id` in every transaction. It leaves the small parts open, and the D-010 note asks for a safe way to log in before the hotel is known.
- **Options and choices (each one a Proposal — to decide, easy to change later):**
  - **Owner login:** `hk_owner` is the admin login from .env (`POSTGRES_USER`), not a new role. Known limit: that login is a superuser (it skips RLS). A separate non-superuser owner can be added later; then the login functions and the seed need their own small policy.
  - **Migrations:** a one-time `migrate` service in docker-compose runs `alembic upgrade head` as the owner and stops. The api then starts as `hk_app`.
  - **App password:** `HK_APP_PASSWORD` in .env. Each migrate run sets the `hk_app` password from it, so they always match. Compose stops with a clear message if it is missing.
  - **No hotel set:** the policy uses `nullif(current_setting('app.hotel_id', true), '')::uuid`, so a missing or ended setting gives 0 rows and no error.
  - **Login before the hotel is known:** two database functions, `hotel_of_user` and `hotel_of_email`, run as the owner and give back only the hotel id of an active user. Only `hk_app` may call them.
  - **Rights:** `audit_log` read + add only (append-only, DATA_MODEL §2 rule 3). `hotels` read + change only (the seed makes hotels). No automatic rights for future tables: each new hotel table must grant rights and add its wall in its migration; a test fails if one is missing.
- **Why:** Smallest build that meets DATA_MODEL §6 and lets the tests really run as `hk_app`. Each choice can be changed with one migration.
- **Date:** 2026-12-08

## D-012 — Commit only when the owner asks
- **Context:** docs/MASTER_PROMPT.md and CLAUDE.md said "commit after every finished task". The QA Army safety rules (CLAUDE.md) say "commit only when the owner asks". They clashed.
- **Choice:** the owner chose "commit only when the owner asks". This wins over MASTER_PROMPT "Commit after every finished task". Never commit secrets still stands.
- **Why:** Nothing is saved to git without the owner's OK.
- **Date:** 2026-12-08

## D-013 — One git branch per phase
- **Context:** Phase 1 work up to P1-T06 was done on main. The QA Army safety rules (CLAUDE.md) say new work goes on its own branch.
- **Choice:** the owner chose one branch per phase, named `phase-N` (for example `phase-1`), made from main. It joins main only after the owner approves the phase gate. Work already on main stays there.
- **Why:** main only holds approved work; one branch at a time is easy to follow.
- **Date:** 2026-12-08

## D-014 — Short report in the chat, full A–J report in a file
- **Context:** CLAUDE.md asks for a Simple Report under 200 words. The QA Army rules ask for the full A–J report after every task. They clashed.
- **Choice:** the owner chose: the chat gets the Simple Report plus a link; the full A–J report is saved in docs/evidence/phase-N/<task-id>-qa-report.md.
- **Why:** the chat stays short and easy; the full proof is kept with the other evidence.
- **Date:** 2026-12-08

## D-015 — QA Army reuses the project's existing files
- **Context:** The QA Army master prompt asks for security-privacy-reviewer, code-reviewer, progress/IMPLEMENTATION_LOG.md and an error-knowledge/ folder. This project already has the same things under other names.
- **Choice:** the owner chose to keep the reuse: security-reviewer (team 3), lead-reviewer (team 7), docs/PROGRESS.md + logs/phase-N/ session logs, docs/ISSUES.md + docs/investigations/. No duplicate files.
- **Why:** one place for each fact, so nothing goes out of step.
- **Date:** 2026-12-08
