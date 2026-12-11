# Phase 3 — Staff app, Supervisor board, Front Desk view

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

The phone app for cleaners, the live board for supervisors and the room board for the front desk. The phone app keeps working without internet and sends the actions later.

**POC scope (D-025, 2026-12-10).** Only the screens the one demo flow needs: the cleaner's My rooms, checklist and Start / Finish (P3-T01–T03); the supervisor list, refreshed every 10 seconds (P3-T09); the supervisor Pass / Fail screen, no AI (P3-T18); the manager room screen with the "Guest checked out" demo button (P3-T19); and one small API for these screens (P3-T20). Photos, damage, DND, supplies, offline mode, drag to reassign, delayed tasks and the Front Desk board are LATER. LATER tasks became skipped when Phase 2 closed (D-027). One combined review (P3-T16 merged into P3-T15).

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 3.1 | Cleaner phone basics | P3-T20, P3-T01, P3-T02, P3-T03, P3-T06 | Small API works inside one hotel only; cleaner sees My rooms, ticks the fixed checklist, taps Start / Finish. P3-T06 (DND / refused) is LATER (D-025). |
| 3.2 | Photos, damage and supplies — LATER (D-025) | P3-T04, P3-T05, P3-T07 | LATER (D-025). Not built in the POC. |
| 3.3 | Offline — LATER (D-025) | P3-T08 | LATER (D-025). Not built in the POC. |
| 3.4 | Supervisor and manager screens | P3-T09, P3-T18, P3-T19, P3-T10, P3-T11 | Supervisor list refreshes every 10 s; supervisor taps Pass or Fail (Fail sends the room back to the same cleaner); manager sees every room with counts by state and can tap "Guest checked out". P3-T10 and P3-T11 are LATER (D-025). |
| 3.5 | Front Desk — LATER (D-025) | P3-T12 | LATER (D-025). The manager screen shows Ready in the POC. |
| 3.6 | Proof and close | P3-T13, P3-T14, P3-T15, P3-T16, P3-T17, P3-T21 | One end-to-end Playwright test of the demo flow (Fail → rework → Pass included) at phone and desktop size; short test report; one combined review; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P3-T01 | Staff "My rooms" screen | frontend-engineer | review | — |
| P3-T02 | One fixed checklist in code: must-do items + restocked tick (D-025) | backend-engineer | review | — |
| P3-T03 | Start / Finish buttons (Pause LATER, D-025) | frontend-engineer | review | — |
| P3-T04 | Photos linked to checklist items (location data removed; files not in the database) | backend-engineer | skipped | — |
| P3-T05 | Damage report | frontend-engineer | skipped | — |
| P3-T06 | DND and refused-service buttons | frontend-engineer | skipped | — |
| P3-T07 | Supply requests | frontend-engineer | skipped | — |
| P3-T08 | Offline queue (service worker + Dexie) + one offline clash rule (O5) | frontend-engineer | skipped | — |
| P3-T09 | Supervisor board: plain list, refreshes every 10 seconds (D-025) | frontend-engineer | review | — |
| P3-T10 | Drag to reassign, with an over-limit warning | frontend-engineer | skipped | — |
| P3-T11 | Show delayed tasks by arrival time | backend-engineer | skipped | — |
| P3-T12 | Front Desk board + "rush this room" | frontend-engineer | skipped | — |
| P3-T13 | One end-to-end Playwright test at phone and desktop size (D-025) | qa-engineer | review | — |
| P3-T14 | Test report in docs/evidence/phase-3/TEST_REPORT.md | qa-engineer | review | docs/evidence/phase-3/TEST_REPORT.md |
| P3-T15 | One combined review: code + security (D-025) | lead-reviewer | review | docs/evidence/phase-3/P3-T15-qa-report.md |
| P3-T16 | Security review | security-reviewer | skipped | — |
| P3-T17 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | review | logs/phase-3/2026-12-10-session.md |
| P3-T18 | Supervisor inspection screen: Pass / Fail (no AI) | frontend-engineer | review | — |
| P3-T19 | Manager room screen: all rooms, counts by state, "Guest checked out" demo button | frontend-engineer | review | — |
| P3-T20 | Small API for the POC screens; agent #3 as code only; task statuses cleaning and inspecting (new migration) | backend-engineer | review | — |
| P3-T21 | Remove Demo Hotel B from the demo data and its tests (D-032) | database-engineer | review | — |

## What is finished

Nothing yet.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [ ] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); security notes cleared.
- [ ] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-3/.
- [ ] Every "must never" rule touched has a passing test.
- [ ] No skipped tests without an ISSUES.md entry.
- [ ] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green.
- [ ] Simple Report sent.
- [ ] Every screen works at phone and desktop size (Playwright + screenshots).
- [ ] An action done offline is sent later, and a clash is shown to the supervisor. — LATER (D-025)
- [ ] Front Desk can never change a room status (test). — LATER (D-025); in the POC, cleaners and the manager screen can never set Ready (only #4 can).

## Log

Session logs: [logs/phase-3/](../../logs/phase-3/) (one file per session: `YYYY-MM-DD-session.md`).

- 2026-12-11: Owner asked to remove the `specs/` folder. It held only a placeholder README (P1-T13). Removed with `git rm`; nothing else used it. Not committed (D-012).
- 2026-12-10: ISS-046 fixed (Fail after Pass or Ready, newest-task guard; P3-T18). Proof: `make test` 214, `make e2e` 20; [ISS-046-qa-report.md](../evidence/phase-3/ISS-046-qa-report.md). Not committed (D-012).
- 2026-12-10: Demo Hotel B removed (D-032, P3-T21). Proof: `make test` 211 (3 Hotel B tests removed), `make e2e` 18 (2 Hotel B tests removed). Not committed (D-012).
