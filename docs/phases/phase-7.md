# Phase 7 — Hardening and demo

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

Make it solid and ready to show: second language, time zones, data clean-up jobs, rate limits, a full security check, a full test run, a 15-minute demo story and short guides.

**POC scope (D-025, 2026-12-10).** Phase 7 keeps only: the demo script with "how to run" notes (P7-T08), the final report that says honestly which plan success measures the POC does not meet (P7-T10, see PI-30), one light combined review (P7-T12) and the close (P7-T14). Everything else is LATER: tasks stay todo now and become skipped when Phase 6 closes.

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 7.1 | Language and time zones — LATER | P7-T01, P7-T02 | LATER (D-025). Second language on every screen; times shown in the hotel's time zone; i18n spec passes. |
| 7.2 | Data clean-up and rate limits — LATER | P7-T03, P7-T04 | LATER (D-025). Old data deleted on time; rate limits answer 429. |
| 7.3 | Full checks — LATER | P7-T05, P7-T06, P7-T07 | LATER (D-025). Full security review; plan §8 quality targets met; full Playwright regression on desktop and phone. |
| 7.4 | Demo and guides | P7-T08, P7-T09, P7-T10 | DEMO_SCRIPT with "how to run" notes; final report with every success measure (met or not, PI-30). P7-T09 (guides per role) is LATER (D-025). |
| 7.5 | Proof and close | P7-T11, P7-T12, P7-T13, P7-T14 | One light combined review; Simple Report; STOP. P7-T11 and P7-T13 are LATER (D-025). |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P7-T01 | Second language | frontend-engineer | todo | — |
| P7-T02 | Time zones per hotel | backend-engineer | todo | — |
| P7-T03 | Data retention jobs (delete old data on time) | backend-engineer | todo | — |
| P7-T04 | Rate limits | backend-engineer | todo | — |
| P7-T05 | Full security review | security-reviewer | todo | — |
| P7-T06 | Quality targets from plan §8 | qa-engineer | todo | — |
| P7-T07 | Full Playwright regression on desktop and phone | qa-engineer | todo | — |
| P7-T08 | docs/DEMO_SCRIPT.md (15-minute story + how to run it) | docs-writer | todo | — |
| P7-T09 | One-page guide per role | docs-writer | todo | — |
| P7-T10 | Final report: result for every success measure + list of what is POC-only | project-manager | todo | — |
| P7-T11 | Test report in docs/evidence/phase-7/TEST_REPORT.md | qa-engineer | todo | — |
| P7-T12 | One light combined review: code + security (D-025) | lead-reviewer | todo | — |
| P7-T13 | Security review | security-reviewer | todo | — |
| P7-T14 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — |

## What is finished

Nothing yet.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [ ] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); security notes cleared.
- [ ] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-7/.
- [ ] Every "must never" rule touched has a passing test.
- [ ] No skipped tests without an ISSUES.md entry.
- [ ] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green.
- [ ] Simple Report sent.
- [ ] Every success measure in plan §9 has a result.
- [ ] Every quality target in plan §8 is met or listed as an issue.
- [ ] Full regression green on desktop and phone.

## Log

Session logs: [logs/phase-7/](../../logs/phase-7/) (one file per session: `YYYY-MM-DD-session.md`).

- No entries yet.
