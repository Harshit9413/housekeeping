# CLAUDE.md — Hotel Housekeeping Intelligence Platform (POC)

A smart control room for hotel housekeeping. It knows every room's state, gives cleaners the right rooms in the right order, and tells the front desk and the manager the moment a room is ready. 12 agents, one Orchestrator, a two-way link to the hotel's PMS (main booking system).

**Read docs/PROJECT_PLAN.md first.** It is the source of truth. Never edit it. Gaps go to docs/PLAN_ISSUES.md. Accepted changes are in docs/DECISIONS.md (D-006 wins where it differs from the plan).

Working rules: docs/MASTER_PROMPT.md. The owner is not a developer: easy words, short sentences, explain jargon in brackets.

## Where things are

| What | Where |
|---|---|
| Plan, rules, decisions | docs/PROJECT_PLAN.md, docs/MASTER_PROMPT.md, docs/DECISIONS.md, docs/PLAN_ISSUES.md |
| Research | docs/RESEARCH_SUMMARY.md, docs/research/ |
| Design docs | docs/ARCHITECTURE.md, docs/TECH_STACK.md, docs/ROOM_STATES.md, docs/EVENTS.md, docs/DATA_MODEL.md, docs/AGENT_CONTRACTS.md, docs/PERMISSIONS.md, docs/API_SPEC.md, docs/UI_SPEC.md, docs/TEST_PLAN.md, docs/GLOSSARY.md |
| Flows and traceability | docs/FLOWS.md (13 step-by-step stories), docs/TRACEABILITY.md (every plan line → design → flow → screen → task → code → test) |
| Phases and tasks | docs/PHASES.md, one file per phase in docs/phases/phase-N.md, each split into sub-phases (N.1, N.2 …) |
| Tracking | docs/PROGRESS.md, docs/ISSUES.md, logs/phase-N/YYYY-MM-DD-session.md |
| Proof (screenshots, test reports) | docs/evidence/phase-N/ |
| Project agents and skills | .claude/agents/, .claude/skills/ |

## The 4 safety rules (plan §1)

1. AI only reads messy input (text, voice, photos) and writes summaries from numbers made by code. AI never sets a room status, a number, a stock level or a decision.
2. A person approves sensitive actions: guest charges, lost-item returns, purchase orders, inspection overrides, closing a repair without proof.
3. A room is "ready" only when every fixed rule for that hotel passes. Code only. Only agent #4 (Room Readiness) can set it.
4. Everything is traceable: who or what changed it, when, and why.

Also never: store photos or ID images in the database, photograph people, put secrets or guest data in logs, use real guest data in tests, read .env files, commit secrets (keep .env.example), install Ollama or run model tests (D-005), skip a phase gate, say "done" without proof.

## Run and test

No application code yet (Phase 0). Phase 1 adds `make up` and `make test`.

- Check the phase files: `python3 scripts/check_phases.py`

## After every task

Update docs/PROGRESS.md, docs/phases/phase-N.md and logs/phase-N/YYYY-MM-DD-session.md, then run `python3 scripts/check_phases.py`. Commit. Details: .claude/skills/logging-and-progress.

## Simple Report (every task and phase, under 200 words)

**What I did** — 3 to 5 bullets, plain words
**What works now** — what the owner can click, see or run, with the exact command or URL
**What is not done / problems** — honest
**What I need from you** — approvals, keys, decisions, or "nothing"
**Next step**

Then STOP and wait for the owner's "go" (or "approved" at the end of Phase 0).
