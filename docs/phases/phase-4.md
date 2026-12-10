# Phase 4 — AI phase

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

Add AI where it helps: reading room photos (#3), damage reports and voice notes (#5), and repairs (#6). People approve the sensitive steps. A 50-photo test shows how often the AI agrees with a person.

**LATER (D-025, 2026-12-10): whole phase postponed until after the POC.** Task IDs stay so links still work. Tasks stay todo now and become skipped when the phase before closes.

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 4.1 | AI gateway — LATER | P4-T01, P4-T11 | LATER (D-025). Gateway logs model, tokens and cost in ai_calls; CI runs in fake AI mode only. |
| 4.2 | Room Inspection — LATER | P4-T02, P4-T07, P4-T09, P4-T10 | LATER (D-025). The simple Pass / Fail of P4-T07 moved to P3-T18. #3 gives Pass / Fail / Needs review (X6); review screen works; 50-photo result reported (the check runs only after the owner's explicit approval — PI-23). |
| 4.3 | Damage and approvals — LATER | P4-T03, P4-T04 | LATER (D-025). #5 turns photo/voice into a report; guest-charge drafts wait in the approvals inbox. |
| 4.4 | Maintenance — LATER | P4-T05, P4-T06 | LATER (D-025). #6 makes repair jobs and room blocks; test_repair_close_approver_not_requester passes. |
| 4.5 | Staff intake — LATER | P4-T08 | LATER (D-025). Optional intake works and only routes; it never sets a status. |
| 4.6 | Proof and close — LATER | P4-T12, P4-T13, P4-T14, P4-T15 | LATER (D-025). TEST_REPORT, reviews done; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P4-T01 | AI gateway: vision, text, speech-to-text, embeddings scaffold, cost log (ai_calls), per-hotel limits, fake mode (provider: X2 open) | ai-engineer | todo | — |
| P4-T02 | Agent #3 Room Inspection; "needs review" = score below threshold OR a code rule fires (X6) | ai-engineer | todo | — |
| P4-T03 | Agent #5 Damage Reporting with voice notes and guest-charge drafts | ai-engineer | todo | — |
| P4-T04 | Approvals inbox (guest charges go here) | backend-engineer | todo | — |
| P4-T05 | Agent #6 Maintenance Coordination with room blocks | backend-engineer | todo | — |
| P4-T06 | Maintenance app ("after" photo before Done when required) | frontend-engineer | todo | — |
| P4-T07 | Inspection review screen: Approve / Send back / Override with reason | frontend-engineer | todo | — |
| P4-T08 | Optional staff intake | frontend-engineer | todo | — |
| P4-T09 | Build the labelled 50-photo test set (clean, dirty, damaged, blurry) and score agreement with a person (O2) | ai-engineer | todo | — |
| P4-T10 | Check the 50-photo result and report it (O2) | qa-engineer | todo | — |
| P4-T11 | CI uses fake AI mode only | devops-engineer | todo | — |
| P4-T12 | Test report in docs/evidence/phase-4/TEST_REPORT.md | qa-engineer | todo | — |
| P4-T13 | Code review | lead-reviewer | todo | — |
| P4-T14 | Security review | security-reviewer | todo | — |
| P4-T15 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — |

## What is finished

Nothing yet.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [ ] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); security notes cleared.
- [ ] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-4/.
- [ ] Every "must never" rule touched has a passing test.
- [ ] No skipped tests without an ISSUES.md entry.
- [ ] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green.
- [ ] Simple Report sent.
- [ ] AI never sets a room status, number, stock level or decision (tests).
- [ ] A guest charge cannot be sent without a person's approval (test).
- [ ] 50-photo agreement result is written down (only after the owner's explicit approval — PI-23).
- [ ] CI runs with fake AI only; no live AI call without the owner's OK.

## Log

Session logs: [logs/phase-4/](../../logs/phase-4/) (one file per session: `YYYY-MM-DD-session.md`).

- No entries yet.
