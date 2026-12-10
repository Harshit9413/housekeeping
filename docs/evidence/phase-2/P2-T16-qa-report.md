# P2-T16 — One combined review: code + security (A–J)

Date: 2026-12-10 · Branch: phase-2 · Range: `main..phase-2` (merge base 6e22689 → c63d514, 14 commits) · Risk level: review only (no code changed) · Owner: "and also go on 16"

## A. Task summary

The one end-of-phase review for Phase 2 (D-025; P2-T17 security review merged in). Two read-only reviewers looked at every changed code file in the range: lead-reviewer (code) and security-reviewer (security). Findings were checked against the code before being written down. Nothing was fixed: fixes need the owner's go (bug fix in a Major area).

## B. File change table

| File | Change |
|---|---|
| docs/evidence/phase-2/P2-T16-qa-report.md | New (this report) |
| docs/ISSUES.md | New ISS-037 (review findings + owner question) |
| docs/PROGRESS.md, docs/phases/phase-2.md, docs/WORK_DIARY.md, logs/phase-2/2026-12-10-session.md | Tracking |

## C. Functionality protection

Nothing removed, renamed or changed. No code, test or migration touched. Reviewers used probes in the scratchpad only, against the throwaway test database.

## D. QA Army

| Team | Result |
|---|---|
| lead-reviewer (code) | **GO, pass with fixes.** 0 blockers, 1 MAJOR, 2 MINOR, 4 nits. pr-review-toolkit not installed: manual checklist. |
| security-reviewer | **GO, cleared with fixes.** 0 blockers, 1 MINOR (M-1), 2 notes. security-guidance plugin not installed: checklist. |
| qa-verifier (baseline, run by me) | `sg docker -c "make check"`: ALL RUN CHECKS PASSED; `sg docker -c "uv run pytest -q"`: 202 passed. |
| senior-qa-tester, database-reviewer | Covered inside the two reviews (DB grants, RLS, migrations up/down). |
| ui-accessibility-reviewer | N/A: no screen. |
| error-investigator | N/A: nothing failed. |

## E. Safety rules (verified in code)

- Rule 1: no AI anywhere in worker/ or db/. Routing is a fixed table (orchestrator.py:22-28).
- Rule 3: only agent #4 sets Ready (a04 agent.py), DB trigger 0009:50-59 refuses anyone else; tested (test_orchestrator.py:160). Gap: M-1 below.
- Rule 4: every room change has a history row (deferred trigger + 0010 version +1 check). Tasks have no history (known, ISS-033 (4)).
- Hotel wall: all 6 new tables have hotel_id, RLS enabled + forced, policy; links include hotel_id; `set_config(..., true)` = SET LOCAL, so nothing leaks between pooled jobs (probe confirmed). Worker takes hotel_id from the job row, not the payload.
- No SQL injection (column names from a fixed list, values bound). No secrets or guest data in logs (`hide_parameters=True`, error type only).

## F. Findings (checked against the code)

| # | Level | Where | What | Smallest fix |
|---|---|---|---|---|
| MAJOR-1 | Major | worker/orchestrator.py:25 | A Pass while the room is still dirty from rework sets condition `inspected`. Task stays not_ready (no Rule 3 break), but ROOM_STATES.md:145 sends Inspected to the PMS later, and Phase 3 screens will show it. On the demo path (test_proof_flow.py "p0" step), which never checks the condition. | Change condition on `inspection_passed` only when it is `clean`; assert `dirty` in test_proof_flow. |
| M-1 | Minor (security) | 0009:43 | App login can UPDATE every column of `tasks`; the guard only fires on entering Ready. Probe: `UPDATE tasks SET room_id = <other room> WHERE status='ready'` was allowed → another room shows Ready with no rule check. No code does this today. | New migration: column-limited UPDATE grant (as `jobs`), plus a test. |
| MINOR-1 | Minor | db/jobs.py:46-48, AGENT_CONTRACTS.md:19 | A failed agent run leaves no agent_runs row (rolled back with the job). Contract rule 5 says "result or error". | Docs note: POC errors = failed job + worker log. |
| MINOR-2 | Minor (test) | tests/test_readiness.py:30-34, :200 | `ev()` ignores failed jobs; the other-hotel test passes because both jobs fail, not because #4 ignores them. Wall still holds. | Assert the job is `failed`, as test_orchestrator.py:91-93. |
| N-1 | Note | 0005:49-54 | `next_job()` (owner rights) shows the oldest pending job id + hotel_id to any app session. | Later: separate worker login. |
| N-2 | Note | 0004:43 | App may INSERT `events_outbox.created_at`, which #4 sorts by. | Later: column-limited INSERT. |
| Nits | Nit | rooms.py:5, rules.py:5, orchestrator.py:20, models.py:304 | Stale "comes in P2-T10/T13" comments; blocked list written 3 times; no test for the Ready-guard INSERT branch; `events_outbox.status` never updated. | Later tidy-up. |

All recorded in ISS-037. Already-known items (ISS-031 7/8, ISS-034 (2), ISS-035, ISS-036) were not worse than written, except M-1 (worse than the ISS-036 line).

## G. Tests and checks

`make check` ALL RUN CHECKS PASSED · 202 passed, 0 failed, 0 skipped · check_phases OK · `git diff --check` clean. Lint, format, typecheck: NOT AVAILABLE.

## H. Not done

No fix applied (needs owner go). Not checked: live `make up` run, browser tests, two workers at once (ISS-034 (2)).

## I. Owner decision needed

Fix MAJOR-1 and M-1 now (before the Phase 2 gate), or as the first job of Phase 3? Both are small (about 1 line + 1 test, and 1 migration + 1 test).

## J. Verdict

**GO for the Phase 2 gate** from both reviewers. No blockers.
