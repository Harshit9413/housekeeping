# Phase 5 — Inventory and laundry

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

Track linen (#7), cleaning supplies (#8) and laundry (#9). Laundry owns the batches; Linen owns the stock count. Warn when stock is low and draft purchase orders for a person to approve.

**LATER (D-025, 2026-12-10): whole phase postponed until after the POC.** Task IDs stay so links still work. Tasks stay todo now and become skipped when the phase before closes.

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 5.1 | Stock base — LATER | P5-T01 | LATER (D-025). Stock movements table with hotel_id and RLS. |
| 5.2 | Linen and laundry — LATER | P5-T02, P5-T03, P5-T04 | LATER (D-025). #9 owns batches, #7 owns the stock count; the ownership test passes. |
| 5.3 | Supplies, alerts and purchase drafts — LATER | P5-T05, P5-T06, P5-T07, P5-T08 | LATER (D-025). Supply requests routed; par alerts fire; purchase drafts wait for a person in the approvals inbox. |
| 5.4 | Screens — LATER | P5-T09 | LATER (D-025). Inventory and laundry screens; stock-alerts spec passes. |
| 5.5 | Proof and close — LATER | P5-T10, P5-T11, P5-T12, P5-T13 | LATER (D-025). TEST_REPORT, reviews done; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P5-T01 | Stock movements table | database-engineer | todo | — |
| P5-T02 | Agent #7 Linen Inventory (owns the stock count) | backend-engineer | todo | — |
| P5-T03 | Agent #9 Laundry Management (owns batches) + handover records | backend-engineer | todo | — |
| P5-T04 | Ownership rule test (#9 batches, #7 stock) | qa-engineer | todo | — |
| P5-T05 | Agent #8 Cleaning Supplies + supply-request routing | backend-engineer | todo | — |
| P5-T06 | Par alerts (stock below the set level) | backend-engineer | todo | — |
| P5-T07 | Forecast | backend-engineer | todo | — |
| P5-T08 | Purchase drafts → approvals inbox | backend-engineer | todo | — |
| P5-T09 | Inventory and laundry screens | frontend-engineer | todo | — |
| P5-T10 | Test report in docs/evidence/phase-5/TEST_REPORT.md | qa-engineer | todo | — |
| P5-T11 | Code review | lead-reviewer | todo | — |
| P5-T12 | Security review | security-reviewer | todo | — |
| P5-T13 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — |

## What is finished

Nothing yet.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [ ] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); security notes cleared.
- [ ] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-5/.
- [ ] Every "must never" rule touched has a passing test.
- [ ] No skipped tests without an ISSUES.md entry.
- [ ] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green.
- [ ] Simple Report sent.
- [ ] Only #7 changes linen stock; only #9 changes batches (test).
- [ ] A purchase cannot go out without a person's approval (test).

## Log

Session logs: [logs/phase-5/](../../logs/phase-5/) (one file per session: `YYYY-MM-DD-session.md`).

- No entries yet.
