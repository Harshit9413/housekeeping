# Phase 0 — Setup and planning

Plan: [docs/PHASES.md](../PHASES.md). Status values: todo / doing / review / done / blocked.

## Goal

Get ready before any app code. Check the tools, save the plan, build the team of 12 helper agents, write 12 skills, do the research, write the planning documents. Then stop and wait for the owner to say "approved".

## Sub-phases

Each sub-phase is a small step inside the phase. The grouping is **Proposal — to decide** (not in the plan). A sub-phase is done when all its tasks are done and its exit check is true. Write one line in the session log when a sub-phase finishes. The owner's "go" is still needed only at the end of the whole phase.

| Sub-phase | Name | Tasks | Exit check |
|---|---|---|---|
| 0.1 | Tools and plan | P0-T01, P0-T02 | Tool check written down; plan saved unchanged; PLAN_ISSUES lists the gaps. |
| 0.2 | Team and skills | P0-T03, P0-T04 | 12 sub-agents in .claude/agents/ and 12 skills in .claude/skills/. |
| 0.3 | Research | P0-T05 | Research A–I and RESEARCH_SUMMARY saved, each claim with a source. |
| 0.4 | Design docs and phase files | P0-T06, P0-T07 | Every design doc exists; FLOWS and TRACEABILITY tie each plan line to docs, tasks and tests; `python3 scripts/check_phases.py` passes. |
| 0.5 | Report and approval | P0-T08 | Simple Report sent; owner said "approved" (or sent changes). |

## Tasks

| Task ID | Title | Owner | Status | Done on |
|---|---|---|---|---|
| P0-T01 | Tool check (Step 0) | project-manager | done | 2026-12-07 |
| P0-T02 | Save plan + master prompt, write PLAN_ISSUES | project-manager | done | 2026-12-07 |
| P0-T03 | Create 12 sub-agents | project-manager | done | 2026-12-07 |
| P0-T04 | Create 12 project skills | project-manager | done | 2026-12-08 |
| P0-T05 | Research topics A–I + summary | researcher | done | 2026-12-07 |
| P0-T06 | Planning documents | architect, docs-writer | done | 2026-12-08 |
| P0-T07 | Phase files, phase logs and phase checker | project-manager | done | 2026-12-08 |
| P0-T08 | Simple Report + 10-line plan summary; wait for "approved" | project-manager | done | 2026-12-08 |

## What is finished

- P0-T01: tool check. Installed: superpowers, Docker, Node 22, Python 3.12, git. 7 tools missing; none block Phase 0.
- P0-T02: plan and master prompt saved; docs/PLAN_ISSUES.md lists 26 plan issues (PI-01 … PI-17 on 2026-12-07; PI-18 … PI-26 added on 2026-12-08 by the re-check).
- P0-T03: 12 sub-agents in .claude/agents/.
- P0-T04: 12 project skills in .claude/skills/ (checked by reading; the skill-creator test loop was skipped).
- P0-T05: research A–I in docs/research/ and docs/RESEARCH_SUMMARY.md.
- P0-T06: design docs (ARCHITECTURE, TECH_STACK, ROOM_STATES, EVENTS, DATA_MODEL, AGENT_CONTRACTS, PERMISSIONS, API_SPEC, UI_SPEC, TEST_PLAN, GLOSSARY), CLAUDE.md, FLOWS.md (F1–F13; F13 added 2026-12-08) and TRACEABILITY.md (every plan line → design → flow → screen → task → code → test).
- P0-T07: PHASES.md, docs/phases/phase-0..7.md with sub-phases, logs/phase-0..7/, docs/evidence/, scripts/check_phases.py (with --self-test). On 2026-12-08 the checker was made stricter: it also checks owner, phase and status match, no duplicate or missing rows, "done" has a date, every task is in one sub-phase, the phase gate, and the log folders. PROGRESS.md now lists every task of Phases 1–7 as todo.
- P0-T08: Simple Report sent; owner replied "approved" on 2026-12-08 and accepted the suggested answers for PI-18 … PI-26 (D-007).
- Decisions D-001 … D-007 in docs/DECISIONS.md (D-005: no Ollama, no speed test; D-006: owner accepted the summary's suggestions).

## Checks before the phase is done

- [x] Every Step 4 document exists in docs/ and CLAUDE.md exists at the repo root.
- [x] 12 skills exist in .claude/skills/.
- [x] No application code was written.
- [x] docs/PROJECT_PLAN.md is unchanged.
- [x] `python3 scripts/check_phases.py` passes.
- [x] Owner replied "approved" (or sent changes).

## Log

Session logs: [logs/phase-0/](../../logs/phase-0/) (one file per session: `YYYY-MM-DD-session.md`).

- 2026-12-07 — [session log](../../logs/phase-0/2026-12-07-session.md): tool check, repo created, plan saved, PLAN_ISSUES (17), D-005 (no Ollama), 12 sub-agents, research A–I, RESEARCH_SUMMARY, stopped for owner approval.
- 2026-12-07 — owner: "follow the summary's suggestions, start step 2 and 4" → D-006; skills (P0-T04) and planning docs (P0-T06) started.
- 2026-12-07 — owner asked for phase files, phase logs and a check → P0-T07 started (this file, docs/PHASES.md, scripts/check_phases.py).
- 2026-12-07 — owner asked for design, flows and architecture tied to every plan line → docs/FLOWS.md; owner asked for sub-phases → all phase files split into sub-phases.
- 2026-12-08 — [session log](../../logs/phase-0/2026-12-08-session.md): docs/TRACEABILITY.md written; P0-T04, T06, T07 done; waiting for owner's "approved" (P0-T08).
- 2026-12-08 — owner: "release verify agents to reverify of all things" → 5 checker helpers re-checked Phase 0; checker made stricter; P1–P7 rows added to PROGRESS; 9 owner choices logged (PI-18 … PI-26); 4 fix helpers fixed the confirmed findings in the docs; false "plan names Anthropic" claims corrected in research (source is MASTER_PROMPT §9). PROJECT_PLAN.md not touched.
- 2026-12-08 — owner: "approved" + accepted the suggested answers for PI-18 … PI-26 → D-007 written into the design docs; P0-T08 done; Phase 0 closed.
