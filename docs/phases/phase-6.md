# Phase 6 — Staff Performance, Lost & Found, Analytics and full manager dashboard

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

Add fair, explained staff numbers (#10), lost-item matching (#11) and reports (#12). Finish the manager dashboard.

**LATER (D-025, 2026-12-10): whole phase postponed until after the POC.** Task IDs stay so links still work. Tasks stay todo now and become skipped when the phase before closes.

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 6.1 | Staff Performance — LATER | P6-T01 | LATER (D-025). #10 shows the formula for every measure. |
| 6.2 | Lost & Found — LATER | P6-T02, P6-T03 | LATER (D-025). #11 matches with pgvector inside one hotel only; ID check logged, never stored; return needs approval. |
| 6.3 | Analytics and manager dashboard — LATER | P6-T04, P6-T05 | LATER (D-025). Every number comes from SQL (test_ai_summary_numbers_all_come_from_sql); dashboard shows every plan §7.1 item. |
| 6.4 | Proof and close — LATER | P6-T06, P6-T07, P6-T08, P6-T09 | LATER (D-025). TEST_REPORT, reviews done; Simple Report; STOP. |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P6-T01 | Agent #10 Staff Performance: every measure shows its formula | backend-engineer | todo | — |
| P6-T02 | Agent #11 Lost & Found: matching with pgvector | ai-engineer | todo | — |
| P6-T03 | Lost & Found: ID check logged (never stored), holding-period reminder, return approval | backend-engineer | todo | — |
| P6-T04 | Agent #12 Analytics: SQL only, AI summaries clearly labelled | ai-engineer | todo | — |
| P6-T05 | Manager dashboard: every item in plan §7.1, incl. floor map and AI cost | frontend-engineer | todo | — |
| P6-T06 | Test report in docs/evidence/phase-6/TEST_REPORT.md | qa-engineer | todo | — |
| P6-T07 | Code review | lead-reviewer | todo | — |
| P6-T08 | Security review | security-reviewer | todo | — |
| P6-T09 | Update PROGRESS, ISSUES, DECISIONS, session log; Simple Report; STOP for owner's "go" | project-manager | todo | — |

## What is finished

Nothing yet.

## Checks before the phase is done

Definition of Done (MASTER_PROMPT §11) and these checks:

- [ ] Code reviewed (pr-review-toolkit + lead-reviewer; pr-review-toolkit is not installed yet — see P0-T01); security notes cleared.
- [ ] Unit and integration tests pass; a Playwright test exists for every screen touched, at desktop and phone size; screenshots in docs/evidence/phase-6/.
- [ ] Every "must never" rule touched has a passing test.
- [ ] No skipped tests without an ISSUES.md entry.
- [ ] PROGRESS.md, ISSUES.md, DECISIONS.md and the session log updated; docs updated.
- [ ] `make up` works from a clean clone; `make test` is green.
- [ ] Simple Report sent.
- [ ] No ID image is ever stored (test).
- [ ] A lost-item return needs a person's approval (test).
- [ ] Every item in plan §7.1 has a Playwright test.

## Log

Session logs: [logs/phase-6/](../../logs/phase-6/) (one file per session: `YYYY-MM-DD-session.md`).

- No entries yet.
