# Phase 3 — Staff app, Supervisor board, Front Desk view

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

The phone app for cleaners, the live board for supervisors and the room board for the front desk. The phone app keeps working without internet and sends the actions later.

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 3.1 | Cleaner phone basics | P3-T01, P3-T02, P3-T03, P3-T06 | Cleaner sees My rooms, follows a checklist, taps Start/Pause/Finish, marks DND or Refused. |
| 3.2 | Photos, damage and supplies | P3-T04, P3-T05, P3-T07 | Photos stored outside the database with location data removed; damage report and supply request reach the API. |
| 3.3 | Offline | P3-T08 | offline-finish, offline-clash, offline-reload and offline-photo specs pass. |
| 3.4 | Supervisor board | P3-T09, P3-T10, P3-T11 | Board updates live in under 5 s; drag warns over the limit; delayed tasks show; live-board and live-reconnect specs pass. |
| 3.5 | Front Desk | P3-T12 | Front Desk sees room states and can ask for a rush; test_front_desk_cannot_change_status passes. |
| 3.6 | Proof and close | P3-T13, P3-T14, P3-T15, P3-T16, P3-T17 | Playwright specs for every screen at phone and desktop size; reviews done; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P3-T01 | Staff "My rooms" screen | frontend-engineer | todo | — |
| P3-T02 | Checklists per cleaning type | backend-engineer | todo | — |
| P3-T03 | Start / Pause / Finish buttons | frontend-engineer | todo | — |
| P3-T04 | Photos linked to checklist items (location data removed; files not in the database) | backend-engineer | todo | — |
| P3-T05 | Damage report | frontend-engineer | todo | — |
| P3-T06 | DND and refused-service buttons | frontend-engineer | todo | — |
| P3-T07 | Supply requests | frontend-engineer | todo | — |
| P3-T08 | Offline queue (vite-plugin-pwa + Dexie) + one offline clash rule (O5) | frontend-engineer | todo | — |
| P3-T09 | Live supervisor board (SSE) | frontend-engineer | todo | — |
| P3-T10 | Drag to reassign, with an over-limit warning | frontend-engineer | todo | — |
| P3-T11 | Show delayed tasks by arrival time | backend-engineer | todo | — |
| P3-T12 | Front Desk board + "rush this room" | frontend-engineer | todo | — |
| P3-T13 | Playwright tests for every screen at phone and desktop size | qa-engineer | todo | — |
| P3-T14 | Test report in docs/evidence/phase-3/TEST_REPORT.md | qa-engineer | todo | — |
| P3-T15 | Code review | lead-reviewer | todo | — |
| P3-T16 | Security review | security-reviewer | todo | — |
| P3-T17 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — |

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
- [ ] An action done offline is sent later, and a clash is shown to the supervisor.
- [ ] Front Desk can never change a room status (test).

## Log

Session logs: [logs/phase-3/](../../logs/phase-3/) (one file per session: `YYYY-MM-DD-session.md`).

- No entries yet.
