# Phase 2 — Orchestrator and agents #2, #1, #4

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked / skipped.

## Goal

Events flow in, the Orchestrator routes them, rooms get an order (#2) and a cleaner (#1), and only #4 marks a room Ready. The PMS link (mock PMS, sub-phase 2.1) was removed by the owner (D-020), so events come from our own code and tests for now, and nothing is sent back to a PMS. Keep every task simple.

**POC scope (D-025, 2026-12-10).** Only the one demo flow. P2-T10 adds the `inspection_failed` route (room back to dirty, task back to the same cleaner). P2-T10 also adds migration 0009: `tasks` table, room guard (closes ISS-028) and Ready guard; 0001–0008 are not changed. P2-T12 adds the rework choice (same cleaner if still on shift). P2-T13: #4 reads R4 from `repair_requested` / `repair_done` events and R5 from `rooms.condition` (real data, nothing faked); it counts only the newest cleaning and inspection of the task; the seed adds rule-set version 2 with R2 off for both demo hotels (version 1 unchanged). P2-T14 proves the full flow, Fail → rework → Pass included. P2-T17 is merged into P2-T16 (one combined review). Fix round after P2-T10 (owner: "fix 2 and 3"): migration 0010 tightens the room guard (each change must add 1 to `version`) and allows one open task per room. Owner fixes after P2-T14 (D-026): #1 gives no cleaner in an out_of_order / out_of_service room; a Fail or a blocking `repair_requested` after Ready takes Ready away; no migration changed.

## Sub-phases

Sub-phase 2.1 (mock PMS and adapter: P2-T01, P2-T02, P2-T03) was removed by the owner on 2026-12-10 (D-020). The other numbers stay the same so links still work. Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 2.2 | Events backbone | P2-T04, P2-T05, P2-T06, P2-T07 | Outbox, queue and agent_runs work; test_webhook_same_event_once passes. |
| 2.3 | Room states and rules | P2-T08, P2-T09 | Occupancy, condition, flags and history stored; test_ready_blocked_when_R1_fails … R6 pass. |
| 2.4 | Orchestrator and agents #2, #1, #4 | P2-T10, P2-T11, P2-T12, P2-T13 | Orchestrator routes events; #2 ranks, #1 assigns with a reason; a failed inspection goes back to the same cleaner; test_only_agent_4_can_set_ready passes. |
| 2.5 | Proof and close | P2-T14, P2-T15, P2-T16, P2-T17, P2-T18 | Checkout → Ready proof test (Fail → rework → Pass included); short test report; one combined review; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P2-T04 | Standard events + outbox table | database-engineer | done | 2026-12-10 |
| P2-T05 | Job queue and workers (tool depends on X1) | backend-engineer | done | 2026-12-10 |
| P2-T06 | Idempotency (same event twice is ignored); catch-up poll removed with 2.1 (D-020) | backend-engineer | done | 2026-12-10 |
| P2-T07 | agent_runs log table (X7) | database-engineer | done | 2026-12-10 |
| P2-T08 | Room states: occupancy, condition, flags, history | database-engineer | done | 2026-12-10 |
| P2-T09 | Readiness rule engine R1–R6 with per-hotel settings | backend-engineer | done | 2026-12-10 |
| P2-T10 | Orchestrator (fixed code flow) | backend-engineer | done | 2026-12-10 |
| P2-T11 | Agent #2 Cleaning Priority | backend-engineer | done | 2026-12-10 |
| P2-T12 | Agent #1 Room Assignment (with a reason for each choice) | backend-engineer | done | 2026-12-10 |
| P2-T13 | Agent #4 Room Readiness (the only one that sets Ready) + its "must never" test | backend-engineer | done | 2026-12-10 |
| P2-T14 | Proof test: checkout → prioritised → assigned with reason → clean + inspection pass → Ready | qa-engineer | done | 2026-12-10 |
| P2-T15 | Test report in docs/evidence/phase-2/TEST_REPORT.md | qa-engineer | done | 2026-12-10 |
| P2-T16 | One combined review: code + security (D-025) | lead-reviewer | done | 2026-12-10 |
| P2-T17 | Security review | security-reviewer | skipped | — |
| P2-T18 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | done | 2026-12-10 |

## What is finished

- **Phase 2 closed, 2026-12-10:** owner said "Phase 2 approval." (D-027). Sub-phases 2.2 to 2.5 done; 203 tests pass. Joined main on this computer only, not pushed.
- Sub-phase 2.2 (events backbone), 2026-12-10: outbox (P2-T04), job queue (P2-T05), same event only once (P2-T06), agent_runs log (P2-T07). Exit test `test_webhook_same_event_once` passes. Committed on owner approval, not pushed.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [x] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); no security blockers (minor items carried in ISS-037). Done as one combined code + security review, P2-T16 (D-025); its 2 findings fixed (ISS-037).
- [x] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-2/. Phase 2 touched no screens, so no Playwright test or screenshot was needed.
- [x] Every "must never" rule touched has a passing test. (#1 and #4 have theirs. The two #2 tests for DND and missing data wait for Phase 3, because those #2 features come in Phase 3: ISS-033.)
- [x] No skipped tests without an ISSUES.md entry.
- [x] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green. (`make test` is green, 203 passed; `make up` from a clean clone was not re-checked in Phase 2.)
- [x] Simple Report sent.
- [x] The proof test passes.
- [x] Only agent #4 can set Ready (test).
- [x] A duplicate event changes nothing (test).
- [x] Every agent run is in agent_runs. (Successful runs are logged and tested. A failed run leaves only a `failed` job, with no agent_runs row: carried into Phase 3 in ISS-037.)

## Log

Session logs: [logs/phase-2/](../../logs/phase-2/) (one file per session: `YYYY-MM-DD-session.md`).

- 2026-12-10: owner removed sub-phase 2.1 (D-020). Session log: [2026-12-10](../../logs/phase-2/2026-12-10-session.md).
- 2026-12-10: Phase 2 gate approved by the owner (D-027).
