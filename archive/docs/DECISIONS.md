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

## D-016 — Seed data choices (P1-T07)
- **Context:** P1-T07 asks for 2 hotels. The size of hotel 2 and the floor split (PI-14) were open. Rooms had no table yet.
- **Choice:** the owner chose:
  - Hotel B is small: 5 rooms (101–105) on 1 floor and 1 person per role. Enough to prove the hotel walls.
  - Hotel A floors are 17 + 17 + 16 (PI-14 accepted).
  - Phase 1 work goes on a new `phase-1` branch, made from `qa-army-setup`.
- **Also (small, made while building):**
  - The `rooms` table starts small (migration 0003): number, floor, room type (text until PI-15), PMS room code, version. Occupancy, condition and flags come in P2-T08.
  - The app (`hk_app`) can read, add and change rooms but **not delete** them. Why: rooms are kept for history.
  - The seed runs once. A second run changes nothing and says so. To start over: `make down`, remove the db volume, `make up`, `make seed`.
  - Passwords and PINs are made at random and printed once in the terminal. Only Argon2id hashes are stored.
  - The seed makes its own password hasher with the same settings as `api/auth.py`, so it does not load the web login code. A test checks the settings stay the same.
  - A room number cannot be blank or start or end with a space (database check).
  - If only part of the demo data is there, the seed stops with a plain message and changes nothing.
  - `make seed` rebuilds the image and runs the migrations first, so it works on an older database.
- **Why:** smallest data that proves the walls; nothing secret is kept in files.
- **Date:** 2026-12-09
- **Owner OK:** the owner approved D-016, including every "Also" item (rooms are never deleted by the app), on 2026-12-09.

## D-017 — How browser tests get logins (PI-27)
- **Context:** Playwright (P1-T12) must log in as every role. `make seed` makes random passwords and PINs and shows them only once.
- **Choice:** the owner chose option A:
  - Each Playwright test run uses its own temporary database.
  - It makes its own test users with random logins.
  - The logins are kept in memory only. Passwords and PINs are never saved to a file.
  - The real demo data (the `make up` database) is never touched.
- **Not chosen:** B (one fixed demo password from .env) and C (a logins file that git ignores). Both leave a password somewhere it could leak.
- **Why:** no password is kept anywhere, and the tests use the real seed.
- **Date:** 2026-12-09

## D-018 — Web app skeleton choices (P1-T09)
- **Context:** research docs/research/P1-T09-web-skeleton.md, proposals P-T09-1 to 5.
- **Choice:** the owner said "go" to all five:
  - Pin the versions of the official create-vite `react-ts` template (vite 8.4.2, TypeScript ~7.0.2, @vitejs/plugin-react 6.3.1).
  - In dev the Vite server passes `/api` on to the API, so the browser sees one address. Open the app at `http://localhost:5173`.
  - No router in P1-T09: after login, each role gets one screen from `/auth/me`. Add React Router (declarative) when a role gets a second screen.
  - PWA in the skeleton = manifest + service worker with the default "prompt" update bar. No offline queue yet.
  - Node inside `node:22-alpine` checked: v22.23.5 (meets Vite, i18next and React Router).
- **Known limits:** Safari, and phones on the hotel Wi-Fi (plain http), cannot keep the login cookie until we add HTTPS.
- **Date:** 2026-12-09

## D-019 — Skip the end-of-phase reviews in Phase 1 (P1-T15, P1-T16, P1-T17)
- **Context:** the owner was shown the 3 tasks not started in Phase 1 (code review, security review, close-out report).
- **Choice:** the owner said "ok skip all this", then "continue". The 3 tasks are marked "skipped", not "done".
- **Why it is safe enough:** each task already had its own QA Army check, with a code review (lead-reviewer) and a security review (security-reviewer). Reports: docs/evidence/phase-1/*-qa-report.md.
- **What is lost:** no single review of the whole phase at once. Problems that only show when all parts are seen together may be missed.
- **Not skipped:** the phase gate. Phase 1 joins main only after the owner approves it (D-013). Nothing is committed or pushed without the owner (D-012).
- **Date:** 2026-12-10

## D-020 — Remove sub-phase 2.1 (mock PMS and adapter) from Phase 2
- **Context:** the owner asked to remove 2.1 and go on with Phase 2. They were warned first: the PMS link is the main Phase 2 goal in the plan (lines 6, 188, 252, 258, 266), and the proof test needs it.
- **Choice:** the owner chose "B" (2026-12-10). Removed:
  - P2-T01 (PMS adapter contract), P2-T02 (mock PMS sends events), P2-T03 (mock PMS gets status back with retries);
  - the "catch-up poll" part of P2-T06 (it asks the PMS for missed events).
- **What changed with it:**
  - P2-T04 now depends on P1-T17 (not P2-T01).
  - P2-T14 proof test ends at "Ready"; the "mock PMS shows Clean/Inspected" step is gone. The test makes its own checkout event.
  - P2-T15 covers P2-T04 … P2-T14.
  - Sub-phases 2.2 to 2.5 keep their numbers, so links stay valid.
  - Owner also asked: keep every Phase 2 task simple.
- **What is lost:** no event comes from a hotel system, and "Ready" is not sent back to one. Plan lines 6, 35, 62 and 188 are not met in Phase 2. Tracked in PI-29.
- **Not changed:** docs/PROJECT_PLAN.md (never edited). Phase gate still applies (D-013).
- **Date:** 2026-12-10

## D-021 — Phase 1 gate approved
- **Choice:** the owner said "Phase 1 approved, commit" (2026-12-10). P1-T11 to P1-T14 are now done. Phase 1 (commit 6e22689) joins main (D-013), on this computer only: nothing is pushed.
- **Gate rule:** a task the owner skipped (P1-T15 to P1-T17, D-019) no longer blocks the next phase. scripts/check_phases.py now treats "skipped" like "done" for the gate, with a self-test.
- **Still open:** CI (P1-T11) has not run on GitHub, because nothing is pushed.
- **Date:** 2026-12-10

## D-022 — P2-T04 outbox is a simple POC (five features only)
- **Choice:** the owner asked for a simple POC with only five features and approved the plan ("approved, go ahead", 2026-12-10):
  1. events table (`events_outbox`);
  2. outbox: the event is saved in the same database step as the change (`db/events.py` `add_event`);
  3. no duplicates: UNIQUE(hotel_id, idempotency_key), a repeat is skipped quietly;
  4. hotel wall (row-level security, as in 0002);
  5. status only `pending`, `sent`, `failed`.
- **Not built (differs from DATA_MODEL §3.7):** causation_id, correlation_id, hop_count, attempts, sent_at, last_error; no list of allowed event names; no payload check. No sender, retries, Kafka or PMS link.
- **Risk kept:** "payload holds IDs only" is a rule in code comments and reviews, not a database check.
- **Add later if needed:** each missing column is one small migration.
- **Date:** 2026-12-10

## D-023 — X1 closed: the job queue is Postgres, no library (P2-T05)
- **Choice:** the owner chose option A ("a+go", 2026-12-10). Jobs live in a `jobs` table in PostgreSQL. No Redis, no queue library. This differs from plan §6 (Redis); research D / P3 and docs/research/P2-T05-job-queue.md give the reasons.
- **What is built (simple POC):**
  1. `jobs` table: hotel_id, kind, payload (IDs only), status `pending` / `done` / `failed`; hotel wall; the app cannot delete or rewrite a job;
  2. `add_job` adds a job in the same step as the change, so an undone change never leaves a job;
  3. `next_job()` (SECURITY DEFINER, `FOR UPDATE SKIP LOCKED`) gives the worker the oldest pending job; two workers never take the same job;
  4. `run_one`: success = done; error or unknown kind = failed and the handler's changes are undone; a crashed worker leaves the job pending;
  5. the worker loop runs one job at a time and waits 1 second when idle. No handlers yet. Docker restarts the worker if it stops (`restart: unless-stopped`);
  6. the app may fill in only hotel_id, kind, payload, created_by, updated_by when it adds a job (QA fix).
- **Not built:** retries, timers, priorities, LISTEN/NOTIFY, a `running` status, a dashboard, the outbox sender.
- **Risk kept:** a job that keeps crashing the worker is picked again forever (no attempt count). Add an `attempts` column when a real agent needs it.
- **Date:** 2026-12-10

## D-024 — P2-T09 readiness rules are a simple POC
- **Choice:** the owner answered the 3 plan questions ("1 yes, 2 yes, 3 yes", then "you build", 2026-12-10):
  1. R1, R4, R5 and R6 are always on; a hotel may switch off only R2 (photos) and R3 (inspection). The database refuses any other rule set;
  2. the newest version is the active one. No `is_active` or `effective_from` (differs from DATA_MODEL §3);
  3. the seed gives each demo hotel version 1 with all six rules on.
- **Built:** `readiness_rule_sets` table (migration 0008: add-only, hotel wall), `worker/agents/a04_readiness/rules.py` (`check_ready`, `active_rules`). Code only, no AI.
- **Not built:** gathering the facts, setting Ready, PMS write-back (P2-T13); a screen or API to change rules (PI-26); trusted-staff skips.
- **Plan:** docs/research/P2-T09-readiness-rules.md
- **Date:** 2026-12-10

## D-025 — Simple POC only: the whole plan cut to one demo flow
- **Choice:** the owner approved all 10 decisions (2026-12-10, "I approve all 10 decisions"):
  1. Build only agents #1, #2, #3 (code only, no AI) and #4, plus the Orchestrator. Agents #5–#12 are LATER.
  2. Phases 4, 5 and 6 are LATER (after the POC). Their numbers stay so links still work.
  3. Phase 7 shrinks to the demo script with "how to run" notes, the final report and one light review.
  4. R2 (photos) is off for both demo hotels through a new rule-set version 2. Version 1 stays unchanged (the table is add-only, D-024).
  5. Inspection = the supervisor taps Pass or Fail. No AI. Fail sends the room back to the same cleaner.
  6. A manager "Guest checked out" button stands in for the PMS (booking system) in the demo (PI-29 stays open).
  7. Screens refresh every 10 seconds. No live stream (SSE).
  8. P2-T15–T17 become one short test report plus one combined review (P2-T17 merged into P2-T16).
  9. P2-T09 committed on its own (ea38950). Not pushed.
  10. The room guard is added by a new migration 0009 on the existing rooms table. Migrations 0001–0008 are not changed. This closes ISS-028.
- **The demo flow:** manager taps "Guest checked out" → #2 gives a priority and a reason → #1 picks a cleaner and records a reason → cleaner taps Start, ticks the checklist, taps Finish → #4: "Not ready: waiting for inspection (R3)" → supervisor taps Pass (Fail = back to the same cleaner) → #4: Ready → screens show Ready; every step is logged.
- **R3 (inspection) stays on**, because the supervisor inspects by hand.
- **R4 and R5 without repair or block screens (owner question 1).** #4 reads real data only. Nothing is faked:
  - R5 (room blocked): #4 reads the real `rooms.condition` column (P2-T08). `out_of_order` or `out_of_service` = not ready. No POC screen sets these, so in the demo R5 passes because the room really is not blocked. A test sets `out_of_order` through `change_room()` and proves "Not ready (R5)".
  - R4 (open repair): #4 looks in the existing `events_outbox` table. A `repair_requested` event for the room with no later `repair_done` event = not ready. No POC screen makes these events, so in the demo R4 passes because there really is no open repair. A test adds a `repair_requested` event with `add_event()` and proves "Not ready (R4)".
  - Guard: the checkout route sets the room vacant, and sets it dirty only if it is not out_of_order or out_of_service. A checkout never hides a block.
  - No new tables, screens or services for R4 or R5.
- **Failed inspection (owner question 2), kept simple:**
  - New fixed route: `inspection_failed` → room back to dirty → #1 sends the same task back to the same cleaner (status `assigned`, reason "rework after failed inspection"). If that cleaner is no longer on shift or is absent, #1 makes its normal choice and says so in the reason.
  - #4 counts only the newest `cleaning_done` and the newest inspection event of the task. An inspection older than the newest `cleaning_done` does not count. So after a Fail, the cleaner must Finish again and the supervisor must inspect again.
  - Test: `test_rework_goes_to_same_cleaner`. Built in P2-T10 (route) and P2-T12 (#1 rework).
- **Kept as is:** the hotel wall (row-level security) on every table, login, roles and the existing safety tests.
- **Not built (LATER):** agents #5–#12, AI, photos, damage, DND, supplies, offline mode, drag to reassign, delayed tasks, Front Desk board, PMS link, second language, time zones, retention jobs, rate limits. No new services, no extra tables beyond the `tasks` table already in the P2-T10 plan.
- **How LATER tasks are tracked:** they keep their IDs and stay `todo` with "LATER (D-025)" in PROGRESS notes. Each becomes `skipped` (D-021) when the phase before it closes, because scripts/check_phases.py treats `skipped` as started and the phase gate forbids starting a phase early.
- **Phase gate unchanged:** Phase 3 starts only after Phase 2 is done and the owner says "go".
- **Plan success measures this POC will not meet:** PI-30.
- **Date:** 2026-12-10

## D-026 — Owner answers: blocked rooms, Ready taken back, Pass after a Fail, clean commit
- **Choice:** the owner answered four open questions (2026-12-10). Verbatim:
  - (a) "Out of Order and Out of Service rooms must not receive normal cleaning assignments. They should be handled through the appropriate maintenance or supervisor process." → Agent #1 gives no cleaner to a task in such a room (first assignment, waiting list and rework). The task waits as `pending` with a clear reason. Answers ISS-034 (1).
  - (b) "Do not commit the 19 unrelated blank-line changes. Keep the commit clean and limited to P2-T14." → Done in commit 16635d6.
  - F-2: "If a room is Ready and a later inspection fails or a blocking repair is reported, remove its Ready status. It must pass the readiness checks again before becoming Ready." → A Fail after Ready sends the task back as rework (#1). A new `repair_requested` route sends the room to #4, which sets `not_ready` (R4). Ready comes back only when #4 passes every rule again, at the next Finish or Pass. Answers ISS-034 (3) and ISS-035 F-2.
  - F-3: "A new Pass after correcting a failure can be accepted normally, provided the result is recorded. A person must approve any direct override that skips the normal correction and reinspection process." → No code needed now: after a Fail, #4 already needs a new Finish and a new Pass, and every step is logged. There is no override button in the POC. If one is built later, it needs a person's approval (safety rule 2, PI-07). Answers ISS-035 F-3.
- **QA fixes that come with F-2:** a repair counts for R4 only if it blocks the room (`blocks_room` not false; a missing value counts as blocking), so a small repair does not take Ready away. Agent #1's run log now says which task status it came from (`from_status`), so taking Ready away is traceable (safety rule 4).
- **Small change that comes with F-2:** the `room_ready` event key is now `room_ready:{task}:{event id}`, so a second Ready after rework is told to the screens again.
- **Not built (LATER):** an event to unblock a room (a waiting task in a blocked room stays `pending` until then); a "no longer ready" message to the PMS.
- **Date:** 2026-12-10

## D-027 — Phase 2 gate approved
- **Choice:** the owner said "Phase 2 approval." (2026-12-10). P2-T18 is done. Phase 2 (commit 957559c) joins main (D-013), on this computer only: nothing is pushed.
- **LATER tasks (D-025):** P3-T04 to P3-T08, P3-T10 to P3-T12 and P3-T16 become `skipped` now, as D-025 says.
- **Carried into Phase 3 (still open):** owner questions Q1–Q3 in ISS-036; the minor and later items in ISS-037; the LATER items in ISS-033 to ISS-035. ISS-035 M1 must be handled when P3-T02 and P3-T20 build the checklist and restock endpoints: the server must check the role and set those ticks itself, or a room could be called Ready wrongly (safety rule 3). `make up` from a clean clone was not re-checked in Phase 2.
- **Committed:** the owner said "commit" for these gate notes (D-012). Not pushed.
- **Date:** 2026-12-10

## D-028 — Phase 3 screen rules from the owner
- **Choice:** the owner said "go on phase 3" (2026-12-10). The screens follow these owner rules:
  - UI_SPEC E-01 (My rooms) and E-02 (checklist) are kept exactly. Finish is refused while a must-do item is open (the server checks it too).
  - Cleaning tasks start only from the manager's "Guest checked out" button. There is no terminal command for it.
  - It runs on the real backend, database and worker. No mocks. Proof is Playwright at desktop and phone size, with screenshots.
  - Required features are not cut down, and nothing extra is added.
  - Shifts gap: option A. The seed gives each cleaner a shift for today, so agent #1 can give rooms out.
  - The manager's room card shows the room's newest task. So after agent #4 decides, the card says "Ready · <cleaner>". Before, a Ready task was hidden and the card showed only "Vacant · Inspected".
- **Why:** the owner wants to test the whole loop in their own Chrome, and wants to see Ready on the manager screen.
- **Safety:** only agent #4 sets Ready (rule 3); the screens and the API only read it.
- **Date:** 2026-12-10

## D-029 — Web app moves from React + Vite to Next.js (all pages)
- **Choice:** the owner asked for Next.js and approved it (2026-12-10, "you convert this on next.js", "and also change all pages", "go head"). This replaces "Vite" in MASTER_PROMPT (lines 25, 109 and 117), TECH_STACK §2, and the Vite lines of D-018. PROJECT_PLAN.md is not changed.
- **Rule (owner, 2026-12-10): every page uses Next.js.** Every new screen or page is built inside the Next.js app in `web/src/app/` (App Router). No second frontend tool (no Vite, no Create React App, no plain HTML pages).
  - A second screen is a Next.js route (a folder in `web/src/app/`), not React Router. This replaces D-018's line "Add React Router (declarative) when a role gets a second screen".
- **How it works:**
  - `next dev` on port 5173 in Docker. It passes `/api` on to the API, so the browser still sees one address and the login cookie still works (D-018).
  - `npm run build` = `next build` (static files in `web/out/`, no Node server needed) + `sw-build.mjs` (writes the offline helper `out/sw.js`).
  - The app runs only in the browser (`dynamic(..., { ssr: false })`), because it reads the address bar and the phone's saved hotel. Login, PIN login, role home and the update bar are the same React screens as before.
  - Offline helper (service worker): hand-written, about 20 lines (`web/sw.js`), not a package. It never stores `/api` answers. A new version waits until the user taps Reload.
- **Packages:** removed vite, @vitejs/plugin-react, @tailwindcss/vite, vite-plugin-pwa, workbox-window. Added next 16.5.1, @tailwindcss/postcss 4.3.5, postcss 8.5.34, @types/node 26.6.11 (Next adds it for type checks). `npm audit`: 0 findings, so ISS-004 is closed.
- **Research:** docs/research/nextjs-migration.md.
- **Not done yet:** nothing serves `web/out/` in production (the API does not serve it yet). Today Docker runs the dev server, as before.
- **Joined with Phase 3 in the main folder (2026-12-10):** the Phase 3 screens (Manager, Cleaner, Supervisor) run on Next.js too. Two small fixes came with it:
  - Next.js adds its own empty `role="alert"` box (it reads page changes aloud). The cleaning test now picks our warning by its text.
  - The setup link `/?hotel=<id>` is now cleaned from the address bar after the first screen draw, not during it. Next.js counts an address change during a draw as an error (the "1 Issue" badge). The hotel is still saved the same way.
  - The small Next.js "N" badge is turned off in dev (`devIndicators: false`): on a phone it covered the Finish button. Error pop-ups still show.
- **Date:** 2026-12-10

## D-030 — One main folder: Phase 3 and Next.js joined in the main folder
- **Choice:** the owner wants one complete project in the main folder, with Next.js as the frontend (2026-12-10). The owner said "skip the rule add this", so Phase 3 was built before the Phase 2 gate and copied in.
- **How:** the Phase 3 code and paperwork were copied from the Phase 3 folder (worktree). The Next.js change was applied from the `nextjs-web` branch. Its decision D-027 there is D-029 here, because D-027 is the Phase 2 gate.
- **Not copied:** the Phase 3 folder's changed Phase 1 screenshots (P1-T12-*.png). The main folder keeps the approved ones.
- **Still waiting for the owner:** which branch to save this on (a `phase-3` branch already exists in the Phase 3 folder), the commit, and deleting the extra folders. Nothing is committed (D-012).
- **Date:** 2026-12-10

## D-031 — Supervisor cannot Pass a room while restock is not done (ISS-044)

- **Choice:** the owner chose to refuse Pass when the cleaner's newest Finish had Restocked unticked (2026-12-10). The supervisor sees "Restocking is not done. Press Fail so the cleaner can restock." and presses Fail; the room goes back to the cleaner.
- **Why:** before, Pass left the room Not ready (rule R6) with no screen able to move it.
- **Not chosen:** showing restock on S-03, or making Restocked a must-tick at Finish.
- **Date:** 2026-12-10

## D-032 — Demo Hotel B removed (replaces the Hotel B part of D-016)

- **Choice:** the owner chose to delete Demo Hotel B (option C, 2026-12-10). `make seed` now makes only Demo Hotel A (50 rooms, 14 logins).
- **Kept:** the hotel walls (row-level security) and every hotel-wall test. Those tests make their own throwaway second hotel, so the safety proof stays.
- **Removed:** Hotel B in db/seed.py; its 3 tests in tests/test_seed.py and the "only part seeded" check (it cannot happen with 1 hotel); 2 browser tests in tests/e2e/seed.spec.ts (one is now Hotel A only). The local demo database was emptied and seeded again.
- **Lost:** the browser test that showed a Hotel B manager cannot reset a Hotel A PIN. The API test `test_pin_reset_for_another_hotels_user_is_404` still covers it.
- **Old notes:** logs, reports and done-task notes still say "2 hotels". They are history and stay as they were.
- **Date:** 2026-12-10
