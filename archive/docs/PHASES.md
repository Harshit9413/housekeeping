# Phases

The plan in steps. From MASTER_PROMPT §10, with the owner's decision D-006 (2 hotels in the seed, tests in tests/e2e, and more).
Each phase has its own file in docs/phases/ that says what it does, what is finished, the checks, and the log.

Every phase (1–7) goes: Plan → Build → Test → Review (lead-reviewer + security-reviewer) → Log → Simple Report → **STOP** for the owner's "go".

Size: S = small (under half a day), M = medium (about a day), L = large (more than a day). Sizes are estimates.

Each phase is split into sub-phases (N.1, N.2 …). The grouping is **Proposal — to decide**; tasks and IDs are unchanged. The tasks and exit check of each sub-phase are in its phase file.

Check that the phase files match: `python3 scripts/check_phases.py`

## Phase 0 — Setup and planning

Get ready before any app code. Check the tools, save the plan, build the team of 12 helper agents, write 12 skills, do the research, write the planning documents. Then stop and wait for the owner to say "approved".

Phase file: [docs/phases/phase-0.md](phases/phase-0.md)

Sub-phases: 0.1 Tools and plan · 0.2 Team and skills · 0.3 Research · 0.4 Design docs and phase files · 0.5 Report and approval

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P0-T01 | Tool check (Step 0) | project-manager | S | — |
| P0-T02 | Save plan + master prompt, write PLAN_ISSUES | project-manager | S | P0-T01 |
| P0-T03 | Create 12 sub-agents | project-manager | M | P0-T02 |
| P0-T04 | Create 12 project skills | project-manager | M | P0-T03 |
| P0-T05 | Research topics A–I + summary | researcher | L | P0-T03 |
| P0-T06 | Planning documents | architect, docs-writer | L | P0-T05 |
| P0-T07 | Phase files, phase logs and phase checker | project-manager | S | P0-T06 |
| P0-T08 | Simple Report + 10-line plan summary; wait for "approved" | project-manager | S | P0-T04, P0-T06, P0-T07 |

## Phase 1 — Foundation

Build the base the rest stands on: folders, Docker, a small API with a health check, the first database tables, login for every role (PIN on phones), walls between hotels, fake starting data, logging, Makefile and CI.

Phase file: [docs/phases/phase-1.md](phases/phase-1.md)

Sub-phases: 1.1 Repo, Docker and Makefile · 1.2 API and database base · 1.3 Login and hotel walls · 1.4 Web skeleton, CI and Playwright · 1.5 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P1-T01 | Repo folders (api, worker, web, tests) | devops-engineer | S | P0-T08 |
| P1-T02 | Docker Compose: api, worker, db (PostgreSQL 18 + pgvector), queue store (Redis or Postgres — X1 open), web | devops-engineer | M | P1-T01 |
| P1-T03 | FastAPI skeleton with a health check | backend-engineer | S | P1-T02 |
| P1-T04 | First database migrations (Alembic, plain SQLAlchemy 2 — X8) | database-engineer | M | P1-T03 |
| P1-T05 | Login for all 6 roles; PIN login on phones; lock after too many wrong PINs | backend-engineer | M | P1-T04 |
| P1-T06 | Hotel separation in the database (row-level security; app is not the table owner) | database-engineer | M | P1-T04 |
| P1-T07 | Seed script with 2 hotels (X3). Hotel 1: 50 rooms on 3 floors, 8 cleaners, 2 maintenance, 1 supervisor, 1 front desk, 1 manager. Size of hotel 2: Proposal — to decide | database-engineer | M | P1-T06 |
| P1-T08 | Structured logging (no secrets, no guest IDs) | backend-engineer | S | P1-T03 |
| P1-T09 | Web app skeleton (React + TS + Vite + Tailwind + i18next + PWA) with login and empty screens per role | frontend-engineer | M | P1-T05 |
| P1-T10 | Makefile: `make up`, `make test` | devops-engineer | S | P1-T02 |
| P1-T11 | CI (runs the tests on every push) | devops-engineer | M | P1-T10 |
| P1-T12 | Playwright project in tests/e2e (X4), desktop + phone, seed test that logs in as each role | qa-engineer | M | P1-T07, P1-T09 |
| P1-T13 | Run init-agents (Playwright test agents) | qa-engineer | S | P1-T12 |
| P1-T14 | Test report in docs/evidence/phase-1/TEST_REPORT.md | qa-engineer | S | P1-T01 … P1-T13 |
| P1-T15 | Code review | lead-reviewer | S | P1-T14 |
| P1-T16 | Security review | security-reviewer | S | P1-T14 |
| P1-T17 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P1-T14, P1-T15, P1-T16 |

## Phase 2 — Orchestrator and agents #2, #1, #4

Events flow in, the Orchestrator routes them, rooms get an order (#2) and a cleaner (#1), and only #4 marks a room Ready. The PMS link (mock PMS, sub-phase 2.1) was removed by the owner (D-020), so events come from our own code and tests for now, and nothing is sent back to a PMS. Keep every task simple.

Phase file: [docs/phases/phase-2.md](phases/phase-2.md)

Sub-phases: 2.2 Events backbone · 2.3 Room states and rules · 2.4 Orchestrator and agents #2, #1, #4 · 2.5 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P2-T04 | Standard events + outbox table | database-engineer | M | P1-T17 |
| P2-T05 | Job queue and workers (tool depends on X1) | backend-engineer | M | P2-T04 |
| P2-T06 | Idempotency (same event twice is ignored); catch-up poll removed with 2.1 (D-020) | backend-engineer | M | P2-T05 |
| P2-T07 | agent_runs log table (X7) | database-engineer | S | P2-T04 |
| P2-T08 | Room states: occupancy, condition, flags, history | database-engineer | M | P2-T04 |
| P2-T09 | Readiness rule engine R1–R6 with per-hotel settings | backend-engineer | L | P2-T08 |
| P2-T10 | Orchestrator (fixed code flow) | backend-engineer | L | P2-T05, P2-T08 |
| P2-T11 | Agent #2 Cleaning Priority | backend-engineer | M | P2-T10 |
| P2-T12 | Agent #1 Room Assignment (with a reason for each choice) | backend-engineer | L | P2-T11 |
| P2-T13 | Agent #4 Room Readiness (the only one that sets Ready) + its "must never" test | backend-engineer | M | P2-T09 |
| P2-T14 | Proof test: checkout → prioritised → assigned with reason → clean + inspection pass → Ready | qa-engineer | M | P2-T12, P2-T13 |
| P2-T15 | Test report in docs/evidence/phase-2/TEST_REPORT.md | qa-engineer | S | P2-T04 … P2-T14 |
| P2-T16 | One combined review: code + security (D-025) | lead-reviewer | S | P2-T15 |
| P2-T17 | Security review | security-reviewer | S | P2-T15 |
| P2-T18 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P2-T15, P2-T16, P2-T17 |

## Phase 3 — Staff app, Supervisor board, Front Desk view

The phone app for cleaners, the live board for supervisors and the room board for the front desk. The phone app keeps working without internet and sends the actions later.

Phase file: [docs/phases/phase-3.md](phases/phase-3.md)

**POC scope (D-025):** only My rooms, checklist, Start / Finish, the supervisor list (refresh every 10 s), Pass / Fail (P3-T18), the manager room screen (P3-T19) and a small API (P3-T20). The rest is LATER.

Sub-phases: 3.1 Cleaner phone basics · 3.2 Photos, damage and supplies (LATER) · 3.3 Offline (LATER) · 3.4 Supervisor and manager screens · 3.5 Front Desk (LATER) · 3.6 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P3-T01 | Staff "My rooms" screen | frontend-engineer | M | P2-T18 |
| P3-T02 | One fixed checklist in code: must-do items + restocked tick (D-025) | backend-engineer | M | P2-T18 |
| P3-T03 | Start / Finish buttons (Pause LATER, D-025) | frontend-engineer | M | P3-T01, P3-T02 |
| P3-T04 | Photos linked to checklist items (location data removed; files not in the database) | backend-engineer | M | P3-T02 |
| P3-T05 | Damage report | frontend-engineer | S | P3-T04 |
| P3-T06 | DND and refused-service buttons | frontend-engineer | S | P3-T03 |
| P3-T07 | Supply requests | frontend-engineer | S | P3-T01 |
| P3-T08 | Offline queue (service worker + Dexie) + one offline clash rule (O5) | frontend-engineer | L | P3-T03 |
| P3-T09 | Supervisor board: plain list, refreshes every 10 seconds (D-025) | frontend-engineer | L | P2-T18 |
| P3-T10 | Drag to reassign, with an over-limit warning | frontend-engineer | M | P3-T09 |
| P3-T11 | Show delayed tasks by arrival time | backend-engineer | M | P3-T09 |
| P3-T12 | Front Desk board + "rush this room" | frontend-engineer | M | P3-T09 |
| P3-T13 | One end-to-end Playwright test at phone and desktop size (D-025) | qa-engineer | M | P3-T01 … P3-T12 |
| P3-T14 | Test report in docs/evidence/phase-3/TEST_REPORT.md | qa-engineer | S | P3-T01 … P3-T13 |
| P3-T15 | One combined review: code + security (D-025) | lead-reviewer | S | P3-T14 |
| P3-T16 | Security review | security-reviewer | S | P3-T14 |
| P3-T17 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P3-T14, P3-T15, P3-T16 |
| P3-T18 | Supervisor inspection screen: Pass / Fail (no AI) | frontend-engineer | M | P3-T20, P3-T09 |
| P3-T19 | Manager room screen: all rooms, counts by state, "Guest checked out" demo button | frontend-engineer | M | P3-T20 |
| P3-T20 | Small API for the POC screens; agent #3 as code only; task statuses cleaning and inspecting (new migration) | backend-engineer | M | P2-T18 |
| P3-T21 | Remove Demo Hotel B from the demo data and its tests (D-032) | database-engineer | S | P3-T20 |

## Phase 4 — AI phase

Add AI where it helps: reading room photos (#3), damage reports and voice notes (#5), and repairs (#6). People approve the sensitive steps. A 50-photo test shows how often the AI agrees with a person.

Phase file: [docs/phases/phase-4.md](phases/phase-4.md)

**LATER (D-025): whole phase postponed until after the POC.**

Sub-phases: 4.1 AI gateway · 4.2 Room Inspection · 4.3 Damage and approvals · 4.4 Maintenance · 4.5 Staff intake · 4.6 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P4-T01 | AI gateway: vision, text, speech-to-text, embeddings scaffold, cost log (ai_calls), per-hotel limits, fake mode (provider: X2 open) | ai-engineer | L | P3-T17 |
| P4-T02 | Agent #3 Room Inspection; "needs review" = score below threshold OR a code rule fires (X6) | ai-engineer | L | P4-T01 |
| P4-T03 | Agent #5 Damage Reporting with voice notes and guest-charge drafts | ai-engineer | L | P4-T01 |
| P4-T04 | Approvals inbox (guest charges go here) | backend-engineer | M | P4-T03 |
| P4-T05 | Agent #6 Maintenance Coordination with room blocks | backend-engineer | M | P4-T03 |
| P4-T06 | Maintenance app ("after" photo before Done when required) | frontend-engineer | M | P4-T05 |
| P4-T07 | Inspection review screen: Approve / Send back / Override with reason | frontend-engineer | M | P4-T02 |
| P4-T08 | Optional staff intake | frontend-engineer | S | P4-T01 |
| P4-T09 | Build the labelled 50-photo test set (clean, dirty, damaged, blurry) and score agreement with a person (O2) | ai-engineer | M | P4-T02 |
| P4-T10 | Check the 50-photo result and report it (O2) | qa-engineer | S | P4-T09 |
| P4-T11 | CI uses fake AI mode only | devops-engineer | S | P4-T01 |
| P4-T12 | Test report in docs/evidence/phase-4/TEST_REPORT.md | qa-engineer | S | P4-T01 … P4-T11 |
| P4-T13 | Code review | lead-reviewer | S | P4-T12 |
| P4-T14 | Security review | security-reviewer | S | P4-T12 |
| P4-T15 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P4-T12, P4-T13, P4-T14 |

## Phase 5 — Inventory and laundry

Track linen (#7), cleaning supplies (#8) and laundry (#9). Laundry owns the batches; Linen owns the stock count. Warn when stock is low and draft purchase orders for a person to approve.

Phase file: [docs/phases/phase-5.md](phases/phase-5.md)

**LATER (D-025): whole phase postponed until after the POC.**

Sub-phases: 5.1 Stock base · 5.2 Linen and laundry · 5.3 Supplies, alerts and purchase drafts · 5.4 Screens · 5.5 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P5-T01 | Stock movements table | database-engineer | M | P4-T15 |
| P5-T02 | Agent #7 Linen Inventory (owns the stock count) | backend-engineer | M | P5-T01 |
| P5-T03 | Agent #9 Laundry Management (owns batches) + handover records | backend-engineer | M | P5-T01 |
| P5-T04 | Ownership rule test (#9 batches, #7 stock) | qa-engineer | S | P5-T02, P5-T03 |
| P5-T05 | Agent #8 Cleaning Supplies + supply-request routing | backend-engineer | M | P5-T01 |
| P5-T06 | Par alerts (stock below the set level) | backend-engineer | S | P5-T02, P5-T05 |
| P5-T07 | Forecast | backend-engineer | M | P5-T06 |
| P5-T08 | Purchase drafts → approvals inbox | backend-engineer | M | P5-T06 |
| P5-T09 | Inventory and laundry screens | frontend-engineer | M | P5-T02 … P5-T08 |
| P5-T10 | Test report in docs/evidence/phase-5/TEST_REPORT.md | qa-engineer | S | P5-T01 … P5-T09 |
| P5-T11 | Code review | lead-reviewer | S | P5-T10 |
| P5-T12 | Security review | security-reviewer | S | P5-T10 |
| P5-T13 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P5-T10, P5-T11, P5-T12 |

## Phase 6 — Staff Performance, Lost & Found, Analytics and full manager dashboard

Add fair, explained staff numbers (#10), lost-item matching (#11) and reports (#12). Finish the manager dashboard.

Phase file: [docs/phases/phase-6.md](phases/phase-6.md)

**LATER (D-025): whole phase postponed until after the POC.**

Sub-phases: 6.1 Staff Performance · 6.2 Lost & Found · 6.3 Analytics and manager dashboard · 6.4 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P6-T01 | Agent #10 Staff Performance: every measure shows its formula | backend-engineer | M | P5-T13 |
| P6-T02 | Agent #11 Lost & Found: matching with pgvector | ai-engineer | L | P5-T13 |
| P6-T03 | Lost & Found: ID check logged (never stored), holding-period reminder, return approval | backend-engineer | M | P6-T02 |
| P6-T04 | Agent #12 Analytics: SQL only, AI summaries clearly labelled | ai-engineer | M | P5-T13 |
| P6-T05 | Manager dashboard: every item in plan §7.1, incl. floor map and AI cost | frontend-engineer | L | P6-T01, P6-T04 |
| P6-T06 | Test report in docs/evidence/phase-6/TEST_REPORT.md | qa-engineer | S | P6-T01 … P6-T05 |
| P6-T07 | Code review | lead-reviewer | S | P6-T06 |
| P6-T08 | Security review | security-reviewer | S | P6-T06 |
| P6-T09 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P6-T06, P6-T07, P6-T08 |

## Phase 7 — Hardening and demo

Make it solid and ready to show: second language, time zones, data clean-up jobs, rate limits, a full security check, a full test run, a 15-minute demo story and short guides.

Phase file: [docs/phases/phase-7.md](phases/phase-7.md)

**POC scope (D-025):** only the demo script (P7-T08), the final report (P7-T10), one light review (P7-T12) and the close (P7-T14). The rest is LATER.

Sub-phases: 7.1 Language and time zones · 7.2 Data clean-up and rate limits · 7.3 Full checks · 7.4 Demo and guides · 7.5 Proof and close

| Task ID | Title | Owner agent | Size | Depends on |
|---|---|---|---|---|
| P7-T01 | Second language | frontend-engineer | M | P6-T09 |
| P7-T02 | Time zones per hotel | backend-engineer | S | P6-T09 |
| P7-T03 | Data retention jobs (delete old data on time) | backend-engineer | M | P6-T09 |
| P7-T04 | Rate limits | backend-engineer | S | P6-T09 |
| P7-T05 | Full security review | security-reviewer | L | P7-T01 … P7-T04 |
| P7-T06 | Quality targets from plan §8 | qa-engineer | M | P7-T01 … P7-T04 |
| P7-T07 | Full Playwright regression on desktop and phone | qa-engineer | L | P7-T01 … P7-T04 |
| P7-T08 | docs/DEMO_SCRIPT.md (15-minute story + how to run it) | docs-writer | S | P7-T07 |
| P7-T09 | One-page guide per role | docs-writer | M | P7-T07 |
| P7-T10 | Final report: result for every success measure + list of what is POC-only | project-manager | M | P7-T05 … P7-T09 |
| P7-T11 | Test report in docs/evidence/phase-7/TEST_REPORT.md | qa-engineer | S | P7-T01 … P7-T10 |
| P7-T12 | One light combined review: code + security (D-025) | lead-reviewer | S | P7-T11 |
| P7-T13 | Security review | security-reviewer | S | P7-T11 |
| P7-T14 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | S | P7-T11, P7-T12, P7-T13 |
