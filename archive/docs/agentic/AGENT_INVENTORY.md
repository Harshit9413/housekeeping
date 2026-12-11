# Agent inventory

Made 2026-12-09 (agentic audit, Phase 1, read-only).

**Main finding:** there are **0 agents, 0 chains, 0 graph nodes, 0 routers and 0 raw LLM calls in the code today.** No LLM SDK is installed (pyproject.toml, uv.lock). The only background process is an idle worker (worker/__main__.py:8-11). Everything below the "Built" line is **designed only**, in docs/AGENT_CONTRACTS.md. So each field says where the design is, not where the code is.

## 1. Shared design (applies to every product agent)

| Field | Design | Source |
|---|---|---|
| Caller | Only the Orchestrator. Agents never call each other. | docs/AGENT_CONTRACTS.md:15 |
| Input / output | One input event → one result or one error with a code | docs/AGENT_CONTRACTS.md:16, :32-90 |
| Events | Returned, not sent. Orchestrator writes them to the outbox. | docs/AGENT_CONTRACTS.md:17; docs/EVENTS.md:9-15 |
| Model and parameters | Not chosen. Provider is open (X2). No model ID, temperature or `max_tokens` written anywhere. | docs/TECH_STACK.md:37 |
| Prompt location | Not decided. No prompt files exist. | — |
| Memory and state | No conversation memory. State lives in each agent's own tables. Idempotency via UNIQUE on `agent_runs`. | docs/AGENT_CONTRACTS.md:19-20 |
| Errors and retries | Error codes incl. `LOOP_LIMIT`; one retry layer (job runner); numbers open (AC-P2) | docs/AGENT_CONTRACTS.md:77-90 |
| Loop limit | `causation_id` + `hop_count`; number open (AC-P1) | docs/AGENT_CONTRACTS.md:26 |
| Tracing | Own tables `agent_runs`, `ai_calls`, `audit_log` (X7, no OpenTelemetry) | docs/ARCHITECTURE.md:111-120; docs/DECISIONS.md:49 |
| Tests | Named per agent in the design; none written | docs/AGENT_CONTRACTS.md:184-301 |

Side-effect classes used below: **read**, **rev-write** (reversible write to our own database), **external** (leaves our system), **irreversible**.

## 2. Product agents (designed only)

| # | Agent | Design | Purpose | Kind | Tools / writes (class) | Untrusted inputs | Output → consumer | Phase |
|---|---|---|---|---|---|---|---|---|
| — | **Orchestrator** | docs/AGENT_CONTRACTS.md:305-328; P2-T10 | Reads events, starts the next agent, sets some room conditions | code | outbox, job queue, `rooms` condition (rev-write); PMS write-back via adapter (**external**) | PMS events (validated by adapter) | jobs → agents; status → PMS | 2 |
| 1 | Room Assignment | :190-198 | Room → cleaner, with reasons | code | `assignments` (rev-write) | none | `task_assigned` → board, phones | 2 |
| 2 | Cleaning Priority | :200-207 | Ordered room list, reasons, missing-data flags | code + optional LLM | none (result to #1) (read) | guest notes (if LLM used) | list → #1 via Orchestrator | 2 |
| 3 | Room Inspection | :209-217 | Pass / Fail / Needs review | vision + code (code checks first) | `inspections`, `inspection_issues` (rev-write) | **photos, notes** | `inspection_*` → Orchestrator, supervisor | 4 |
| 4 | Room Readiness | :219-227 | Ready / Not ready + failed rules. Only one that may emit `room_ready`. | code only | `rooms` ready state, row lock + version (rev-write) | none | `room_ready` → PMS write-back (**external**), screens | 2 |
| 5 | Damage Triage | :229-236 | Damage record; guest-charge **draft** | vision + LLM | `damage_reports`, `guest_charge_drafts` (rev-write; charge itself is approval-gated) | **photos, text, voice transcript** | `repair_requested` → #6; draft → manager approval | 4 |
| 6 | Maintenance | :238-245 | Repair task, room block | code + optional LLM | `maintenance_requests`, `room_blocks` (rev-write) | unclear request text (if LLM used) | `room_blocked`, `repair_done` → Orchestrator | 4 |
| 7 | Linen Inventory | :247-255 | Stock = sum of movements; par alerts | code | `stock_movements` (append-only) | none | alerts → screens | 5 |
| 8 | Cleaning Supplies | :257-264 | Low-stock alerts; purchase **draft** | code | `stock_movements`, `purchase_drafts` (rev-write; order is approval-gated) | none | draft → approval | 5 |
| 9 | Laundry | :266-274 | Batch status | code | `laundry_batches` (rev-write) | none | `linen_delivered` → #7 | 5 |
| 10 | Staff Performance | :276-283 | Measures with formula shown | code + optional LLM summary | read only | none | screens (supervisor and up) | 6 |
| 11 | Lost and Found | :285-292 | Match found ↔ lost items; return request | embeddings / LLM + code | `lost_items`, `guest_loss_reports`, `item_matches`, `approvals` (rev-write); return is approval-gated | **item descriptions** | match list → front desk; return → approval | 6 |
| 12 | Analytics | :294-301 | SQL numbers; optional "AI summary" | SQL + optional LLM | read only | none (but AI text must only use SQL numbers) | reports → manager | 6 |
| — | **AI gateway** | .claude/skills/ai-gateway/SKILL.md; P4-T01 | The one door to any AI model: masking, fake mode, `ai_calls`, cache, hotel limit | code | provider API (**external**), `ai_calls` (append-only) | everything the AI agents send | validated JSON → calling agent | 4 |
| — | **PMS adapter** | docs/AGENT_CONTRACTS.md:123-180 | Webhook in (signature + timestamp check), catch-up poll, write-back with retries | code | PMS API (**external**) | **PMS webhooks** | standard events → Orchestrator | 2 |

No product agent has an **irreversible** tool. Every money / ID / PO action is a draft plus a person's approval (docs/DATA_MODEL.md:149).

## 3. Built today (not product agents)

| Thing | Where | Notes |
|---|---|---|
| Worker | worker/__main__.py:1-11 | Idle loop, no queue (D-008) |
| Login and role check | api/auth.py:110-127 (`require`), :152 (`/login`), :183 (`/pin-login`), :244 (`/pin-reset`) | Not agents, but the permission wall agents will sit behind |
| Hotel wall | db/__init__.py:18-31; db/migrations/versions/0002_hotel_walls.py:36-50 | `app.hotel_id` set per transaction; RLS FORCE on every hotel table |

**Claude Code helper agents** (help build the project; they are not part of the product): 17 in `.claude/agents/`. Models: `opus` for ai-engineer, architect, lead-reviewer, security-reviewer; `inherit` for the rest. Read-only (Read, Grep, Glob, Bash): database-reviewer, lead-reviewer, qa-verifier, security-reviewer, senior-qa-tester, ui-accessibility-reviewer. Only `researcher` can fetch web pages (untrusted input). Bash is given to all 17, so "read-only" is a rule in their prompts, not a hard limit.

## 4. Flow (designed)

```mermaid
flowchart LR
  PMS[(Hotel PMS / Mock PMS)] -- webhook / poll --> AD[PMS adapter]
  AD -- standard events --> OB[(events_outbox)]
  API[FastAPI: staff, supervisor, front desk] -- app events --> OB
  OB --> OR{Orchestrator}
  OR --> A2[#2 Priority] --> OR
  OR --> A1[#1 Assignment] --> OR
  OR --> A3[#3 Inspection] --> OR
  OR --> A4[#4 Readiness] --> OR
  OR --> A5[#5 Damage] --> OR
  OR --> A6[#6 Maintenance] --> OR
  OR --> A7[#7 Linen]
  OR --> A8[#8 Supplies]
  OR --> A9[#9 Laundry] --> OR
  OR --> A10[#10 Performance]
  OR --> A11[#11 Lost and Found]
  OR --> A12[#12 Analytics]
  A2 & A3 & A5 & A6 & A10 & A11 & A12 -. AI calls .-> GW[AI gateway]
  GW -. provider X2 open .-> LLM[(AI model)]
  GW --> AC[(ai_calls)]
  A5 & A8 & A11 & A6 --> AP[(approvals: person decides)]
  OR -- room_ready / status --> AD
  AD -- write-back --> PMS
  OR --> AR[(agent_runs)]
```
