---
name: agent-contract
description: The fixed contract every one of the 12 housekeeping agents and the Orchestrator must follow — one input, one output, events, idempotent runs, agent_runs logging, "Needs review", owned data. Use this whenever you write, change, review or test an agent, an event, the Orchestrator, or anything that calls an AI provider in this project, even if the change looks small, because breaking the contract breaks the safety rules.
---

# Agent contract

Full detail: docs/AGENT_CONTRACTS.md (per-agent input/output) and docs/EVENTS.md (event list and payloads). This skill gives the rules you must never break. Source: plan §1 and §5, D-006.

## The 4 safety rules (plan §1) — check every agent against them

1. AI only reads messy input (text, voice, photos) and writes summaries from numbers made by code. AI never sets a room status, a number, a stock level or a decision.
2. A person approves guest charges, lost-item returns, purchase orders, inspection overrides and closing a repair without evidence.
3. "Ready" is code only, and only agent #4 sets it.
4. Everything is traceable: who or what, when, why.

## Shape of every agent

1. **Only the Orchestrator starts an agent.** Agents never call each other. Why: one place to see and replay the flow.
2. **One input, one output.** The output is a result, or an error with a reason. Never a half-done state. Why: easy to test and to retry.
3. **Agents talk through events**, not calls. They return events such as `repair_requested`, `inspection_failed`, `repair_done`, `linen_delivered`, `room_ready`. The Orchestrator routes them. Names are `snake_case`, past tense. Full list: docs/EVENTS.md.
4. **An agent changes only its own data.** Example: #7 Linen owns linen stock; #9 Laundry owns batches only and tells #7 through `linen_delivered`. Why: no two agents fight over one row.
5. **Runs are idempotent** (running twice gives the same result). Use an idempotency key from the input event. Why: events can arrive twice.
6. **No agent calls an AI provider directly.** Go through the AI gateway (see the `ai-gateway` skill). Why: one place for masking, cost, logs and fake mode.
7. **Log every run to `agent_runs`**: masked input, output, start/end time, model, tokens, cost, status. AI calls also go to `ai_calls`. Human actions go to `audit_log` (D-006 X7: our own tables, no OpenTelemetry).

## "Needs review" (D-006 X6)

A result goes to "Needs review" when **either** is true:

- the AI score is below the hotel's threshold, **or**
- a fixed code rule fires (for example: photo missing, value out of range, the AI output disagrees with a checklist tick).

Why both: AI self-scores are not reliable (research summary §1 item 5). Never let AI alone decide it is sure.

## The 12 agents (A = uses AI, C = code only)

| # | Agent | Kind | Note |
|---|---|---|---|
| 1 | Assignment | C | Splits rooms by credits; rework goes back here |
| 2 | Priority | C (optional LLM) | Orders rooms after checkout |
| 3 | Inspection | Vision + code | Pass or fail; fail → rework via #1 |
| 4 | Room Readiness | C only | The only one that sets Ready (see `room-states-and-readiness`) |
| 5 | Damage Reporting & Triage | Vision + LLM | Turns photo/voice into a repair request |
| 6 | Maintenance | C (optional LLM) | Repairs; closing without proof needs a person |
| 7 | Linen | C | Owns linen stock |
| 8 | Supplies | C | Purchase orders need a person |
| 9 | Laundry | C | Owns batches; emits `linen_delivered` |
| 10 | Staff Performance | C | Formula shown; no individual data below supervisor; no hidden scores |
| 11 | Lost & Found | pgvector + code | ID check is logged, ID image never stored; return needs a person |
| 12 | Analytics | SQL | Any AI text is labelled "AI summary"; AI never invents numbers |

Main flow: checkout → #2 → #1 → clean → #3 → (fail: rework via #1) or (pass: #4) → PMS write-back and live screens.

Who sets the non-ready conditions (Dirty after checkout, Out of order after a block) is **open: PI-02**. Do not guess; follow docs/ROOM_STATES.md once it is decided.

## Tests every agent needs

- **One test per "must never" rule** in that agent's contract. Example: "#12 never outputs a number that SQL did not produce."
- An idempotency test: same input twice → same output, one row.
- A "Needs review" test for both triggers (low score, code rule).
- AI agents run in **fake mode** in CI (see `testing-playwright` and `ai-gateway`).

Use superpowers `test-driven-development`: write the "must never" test first, watch it fail, then write the agent.

## Before you say an agent is done

- [ ] Input and output match docs/AGENT_CONTRACTS.md
- [ ] It writes only its own tables
- [ ] Every run lands in `agent_runs` with masked input
- [ ] No direct AI provider import in the agent module
- [ ] Every "must never" rule has a passing test
- [ ] superpowers `verification-before-completion` done, then `logging-and-progress`
