# Requirements

Made 2026-12-09 (agentic audit, Phase 1, read-only). The full plan-line → design → task → test map already exists in **docs/TRACEABILITY.md**. This file does not copy it. It lists the requirements that matter for agents, AI and safety, each with its source. Built = there is code and a test today.

Labels: **Built**, **Designed** (in docs, no code yet), **INFERRED** (not written as a rule anywhere; we deduced it).

## A. Safety rules (plan §1)

| ID | Requirement | Source | Status |
|---|---|---|---|
| R-S1 | AI only reads messy input and summarises code-made numbers. Never sets a status, number, stock level or decision. | docs/PROJECT_PLAN.md:25; docs/AGENT_CONTRACTS.md:22 | Designed (Phase 4) |
| R-S2 | A person approves guest charges, lost-item returns, purchase orders, inspection overrides, closing a repair without proof. | docs/PROJECT_PLAN.md:26 | Designed: `approvals` table with `decided_by <> requested_by` (docs/DATA_MODEL.md:149) |
| R-S3 | Ready only when every fixed rule passes. Code only. Only agent #4 sets it. | docs/PROJECT_PLAN.md:27; docs/AGENT_CONTRACTS.md:219 | Designed (Phase 2) |
| R-S4 | Every change records who/what, when, why. | docs/PROJECT_PLAN.md:28 | Partly built: `audit_log` (db/models.py:156-171), used by PIN lock/reset (api/auth.py:142, :221, :258) |

## B. Agent rules (plan §5)

| ID | Requirement | Source | Status |
|---|---|---|---|
| R-A1 | Only the Orchestrator starts an agent; agents never call each other. | docs/PROJECT_PLAN.md:84; docs/AGENT_CONTRACTS.md:15 | Designed (P2-T10, docs/PHASES.md:80) |
| R-A2 | One input, one output: a result or an error with a reason. | docs/PROJECT_PLAN.md:85 | Designed (error codes docs/AGENT_CONTRACTS.md:77-86) |
| R-A3 | Agents return events; the Orchestrator decides what runs next. Events go in an outbox. | docs/PROJECT_PLAN.md:86; docs/EVENTS.md:11-15 | Designed |
| R-A4 | An agent changes only its own data. | docs/PROJECT_PLAN.md:87 | Designed |
| R-A5 | Every run logged: masked input, output, time, model, tokens, cost. | docs/PROJECT_PLAN.md:88; docs/DATA_MODEL.md:151-152 | Designed (`agent_runs` P2-T07, `ai_calls` P4-T01) |
| R-A6 | Same event twice → no double work. | docs/PROJECT_PLAN.md:89; docs/AGENT_CONTRACTS.md:20 | Designed: UNIQUE(hotel_id, agent_name, input_event_id) |
| R-A7 | Below the confidence threshold → "Needs review", never a guess. | docs/PROJECT_PLAN.md:90; docs/AGENT_CONTRACTS.md:94-106 | Designed; threshold number open (AC-P3) |
| R-A8 | Loop guard: `causation_id` + `hop_count`; chain stops above a limit. | docs/AGENT_CONTRACTS.md:26 | Designed; limit open (AC-P1) |
| R-A9 | One retry layer only (the job runner). | docs/AGENT_CONTRACTS.md:90 | Designed; numbers open (AC-P2) |
| R-A10 | No agent writes to the PMS; write-back only from status events. | docs/AGENT_CONTRACTS.md:25 | Designed |

## C. AI gateway

| ID | Requirement | Source | Status |
|---|---|---|---|
| R-G1 | Every AI call goes through one gateway: model choice, per-hotel limits, cost log, fake mode. | docs/PROJECT_PLAN.md:193; docs/AGENT_CONTRACTS.md:21 | Designed (P4-T01, docs/PHASES.md:128) |
| R-G2 | Mask personal data before sending. | .claude/skills/ai-gateway/SKILL.md:24 | Designed |
| R-G3 | Structured output, validated by Pydantic; bad output → error, nothing written. | .claude/skills/ai-gateway/SKILL.md:26 | Designed |
| R-G4 | Photo and note text is untrusted data, not instructions. | .claude/skills/ai-gateway/SKILL.md:28 | Designed; prompt-injection tests are "M6 — to decide" (docs/TEST_PLAN.md:182) |
| R-G5 | Fake mode default in tests and CI; live AI only when the owner says so. | .claude/skills/ai-gateway/SKILL.md:29; docs/DECISIONS.md:66 (PI-23) | Designed |
| R-G6 | Cache answers by input hash; same input never costs twice. | docs/AGENT_CONTRACTS.md:188 | Designed |
| R-G7 | Per-hotel daily AI limit. | docs/AGENT_CONTRACTS.md:188 (DM-P1) | Designed; column open |
| R-G8 | AI text shown to a person is labelled "AI summary". | .claude/skills/ai-gateway/SKILL.md:19 | Designed |
| R-G9 | AI provider not decided (X2). No Ollama, no model tests (D-005). | docs/DECISIONS.md:31, :53 | Open |

## D. Security and privacy (plan §8)

| ID | Requirement | Source | Status |
|---|---|---|---|
| R-P1 | Guest data minimal, masked in logs, never in tests. | docs/PROJECT_PLAN.md:244 | Partly built: log masking (api/logs.py; tests/test_logs.py) |
| R-P2 | Photos: rooms only, never people; 90-day keep. | docs/PROJECT_PLAN.md:245 | Designed |
| R-P3 | ID images never stored. | docs/PROJECT_PLAN.md:246 | Designed (test planned docs/AGENT_CONTRACTS.md:290) |
| R-P4 | Hashed passwords, role and hotel check on every API. | docs/PROJECT_PLAN.md:248 | Built: Argon2id (api/auth.py:27-28), `require()` (api/auth.py:110), RLS (db/migrations/versions/0002_hotel_walls.py:36-40) |
| R-P5 | Rate limits. | docs/PROJECT_PLAN.md:248 | Not built; scheduled P7-T04 (docs/PHASES.md:201). PIN lock exists (api/auth.py:41-42) |
| R-P6 | Secrets only in environment settings. | docs/PROJECT_PLAN.md:248 | Built (api/auth.py:33) |
| R-P7 | Every agent run logged with its cost. | docs/PROJECT_PLAN.md:249 | Designed |

## E. Success measures (plan §9)

| ID | Requirement | Source | Status |
|---|---|---|---|
| R-M1 | Fake checkout → Ready in mock PMS, every step logged. | docs/PROJECT_PLAN.md:267 | Designed (Phase 2) |
| R-M2 | No room ever Ready with a failed rule (automated test). | docs/PROJECT_PLAN.md:268 | Designed |
| R-M3 | Every must-never rule has a passing test. | docs/PROJECT_PLAN.md:269 | Designed (test names per agent in AGENT_CONTRACTS §6) |
| R-M4 | AI photo check ≥ 80% agreement on 50 photos. | docs/PROJECT_PLAN.md:270 | Designed; needs owner approval first (PI-23) |
| R-M5 | AI cost per room per day measured and shown. | docs/PROJECT_PLAN.md:271 | Designed |

## F. Inferred (not written down anywhere)

| ID | Requirement | Why we think so | Status |
|---|---|---|---|
| R-I1 | AI output must never reach SQL, HTML or shell as raw text. | Follows from R-S1 and R-G3, but no doc says it in those words. | INFERRED |
| R-I2 | AI calls need a time-out and a per-call token cap (`max_tokens`). | Plan §8 sets a 30-second photo answer target (docs/PROJECT_PLAN.md:249); no doc sets token caps per agent. | INFERRED |
| R-I3 | Agents must not share AI cache entries across hotels. | Hotel walls (R-P4) plus the input-hash cache (R-G6); the cache key in docs does not include hotel_id. | INFERRED |
| R-I4 | Password login should also slow down guessing. | PIN login locks after 5 tries (api/auth.py:41); password login has no counter (api/auth.py:152-167). Covered later by rate limits (P7-T04). | INFERRED |
