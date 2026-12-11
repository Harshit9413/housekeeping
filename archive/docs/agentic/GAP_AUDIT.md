# Gap audit (S1–S12)

Made 2026-12-09 (agentic audit, Phase 1, read-only). Standards S1–S12 are the ones in the owner's "Agentic System Audit" prompt. Agents are listed in AGENT_INVENTORY.md.

## Scoring key

Nothing is built yet, so most scores grade the **design**, not code.

| Score | Meaning |
|---|---|
| 0 | Not in code and not in any design doc |
| 1 | Designed on paper only |
| 2 | Designed, and partly built or tested |
| 3 | Built and tested |
| N/A | Does not apply. Example: a code-only agent has no prompt, so S2 does not apply. |

The standards in short: **S1** scope and limits. **S2** prompt layout and checked output. **S3** leak resistance. **S4** token budget. **S5** caching. **S6** paging and tool-output caps. **S7** tool/MCP registry. **S8** human approval tiers. **S9** memory. **S10** tracing. **S11** evals (tests that measure AI quality). **S12** security.

## Matrix

| Agent | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | S11 | S12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Orchestrator | 1 | N/A | N/A | N/A | N/A | N/A | N/A | 1 | 1 | 1 | 1 | 1 |
| #1 Assignment | 1 | N/A | N/A | N/A | N/A | N/A | N/A | 1 | N/A | 1 | 1 | 1 |
| #2 Priority (opt. LLM) | 1 | 1 | 1 | 0 | 1 | N/A | N/A | 1 | N/A | 1 | 1 | 1 |
| #3 Inspection (vision) | 1 | 1 | 1 | 0 | 1 | N/A | N/A | 1 | N/A | 1 | 1 | 1 |
| #4 Readiness | 1 | N/A | N/A | N/A | N/A | N/A | N/A | 1 | N/A | 1 | 1 | 1 |
| #5 Damage (vision + LLM) | 1 | 1 | 1 | 0 | 1 | N/A | N/A | 1 | 1 | 1 | 0 | 1 |
| #6 Maintenance (opt. LLM) | 1 | 1 | 1 | 0 | 1 | N/A | N/A | 1 | 1 | 1 | 1 | 1 |
| #7 Linen | 1 | N/A | N/A | N/A | N/A | N/A | N/A | 1 | N/A | 1 | 1 | 1 |
| #8 Supplies | 1 | N/A | N/A | N/A | N/A | N/A | N/A | 1 | 1 | 1 | 1 | 1 |
| #9 Laundry | 1 | N/A | N/A | N/A | N/A | N/A | N/A | 1 | N/A | 1 | 1 | 1 |
| #10 Performance (opt. LLM) | 1 | 1 | 1 | 0 | 1 | 0 | N/A | 1 | N/A | 1 | 1 | 1 |
| #11 Lost & Found (embeddings) | 1 | 1 | 1 | 0 | 1 | 0 | N/A | 1 | 1 | 1 | 1 | 1 |
| #12 Analytics (opt. LLM) | 1 | 1 | 1 | 0 | 1 | 0 | N/A | 1 | N/A | 1 | 1 | 1 |
| AI gateway | 1 | 1 | 1 | 1 | 1 | N/A | 0 | N/A | N/A | 1 | 1 | 1 |
| PMS adapter | 1 | N/A | N/A | N/A | N/A | 1 | 1 | N/A | 1 | 1 | 1 | 1 |
| **Platform built today** (login, hotel walls, logs) | — | — | 3 (hotel walls) | — | — | — | — | — | — | 2 | — | 2 |

## Evidence per standard

| Std | Why the score | Evidence |
|---|---|---|
| S1 | Every agent has one job and a "must never" list. Loop guard is designed, but its limit (AC-P1) is still open, so no agent has a real cap yet. | docs/AGENT_CONTRACTS.md:13-26, :190-301, :332-345 |
| S2 | Designed: Pydantic-checked output and untrusted photo/note text. Missing: prompt files, prompt layout, a version per prompt file (only a `prompt_version` column), and "≤ 2 retries on bad output". | .claude/skills/ai-gateway/SKILL.md:26, :28; docs/DATA_MODEL.md:152 |
| S3 | Designed: masking, and permissions in code, not in prompts. Missing: an output filter (canary text, secret/guest-data check). Hotel walls are built and tested, so the platform scores 3. | .claude/skills/ai-gateway/SKILL.md:24; db/migrations/versions/0002_hotel_walls.py:36-40; tests/test_rls.py |
| S4 | Only a per-hotel daily AI limit, and its column is still open (DM-P1). No per-agent budget, no `max_tokens`, no trimming. | docs/AGENT_CONTRACTS.md:188 |
| S5 | Designed: an app cache keyed by input hash. Missing: hotel_id in the cache key (risk R4), a time limit (TTL), and the provider's prompt cache. | docs/AGENT_CONTRACTS.md:188 |
| S6 | Agents are plain functions, not AI loops that call tools, so tool-output caps hardly apply. The PMS catch-up poll is designed with paging. No page limits are designed yet for the #10, #11 and #12 reads. | docs/AGENT_CONTRACTS.md:144 |
| S7 | No MCP and no AI tool calling in the design. The PMS adapter has retries and a failure switchboard. The AI gateway has no time-out or circuit breaker (auto-stop after repeated failures) in its design. | docs/AGENT_CONTRACTS.md:160; .claude/skills/pms-adapter |
| S8 | Strong design: drafts plus a person's approval for charges, returns, purchase orders and overrides; the two-person check is a database rule. Not built. | docs/PROJECT_PLAN.md:26; docs/DATA_MODEL.md:149; docs/AGENT_CONTRACTS.md:110-119 |
| S9 | Agents keep no chat memory; state lives in database tables. That is the right choice here. Approvals carry on later from saved rows. | docs/AGENT_CONTRACTS.md:19-20 |
| S10 | We chose our own tables (`agent_runs`, `ai_calls`, `audit_log`) instead of LangSmith or OpenTelemetry (decision X7). Request ID and masked JSON logs are built and tested. No alerts are designed. | docs/ARCHITECTURE.md:111-120; docs/DECISIONS.md:49; api/main.py:45-60; tests/test_logs.py |
| S11 | Test names for every "must never" rule are designed. The 50-photo test covers #3 only and needs owner approval (PI-23). No eval set for #5, #11 or #12. No CI. | docs/TEST_PLAN.md:161, :180-182; docs/DECISIONS.md:66 |
| S12 | Built: Argon2id passwords, role check, hotel walls, PIN lock, masked logs. Missing: rate limits (not until Phase 7), password lockout, CI, lint and type checks, and server-side logout. | api/auth.py:28, :41, :110, :152-167, :233; scripts/check.sh:19-21; docs/PHASES.md:201 |

## Top risks (severity × likelihood, each 1–5)

| # | Risk | Sev | Lik | Score | Fix idea (for Phase 3, not now) |
|---|---|---|---|---|---|
| R1 | Safety numbers still open: loop limit AC-P1, retries AC-P2, "Needs review" threshold AC-P3. If Phase 2 starts without them, chains can loop and weak AI answers can pass. | 4 | 4 | 16 | Decide the numbers before P2-T10 |
| R2 | Password login has no lockout and the API has no rate limit until Phase 7, so passwords can be guessed. | 4 | 3 | 12 | Move a small limit earlier, or count failed logins like PINs |
| R3 | No CI, lint or type check, so mistakes can slip in. | 3 | 4 | 12 | Add a CI job running `make check` (P0/P7 task) |
| R4 | Prompt injection (hidden orders) inside photos, notes or lost-item text for #3, #5 and #11. The tests are "M6, to decide". Code makes the final decision, which limits the damage. | 4 | 3 | 12 | Decide M6; add injection fixtures in fake mode |
| R5 | The AI cache key has no hotel_id, so one hotel could get another hotel's cached answer. | 5 | 2 | 10 | Add hotel_id to the key |
| R6 | AI quality cannot be measured: the provider is not chosen (X2), and model tests are off (D-005, PI-23). | 3 | 3 | 9 | Owner decides X2 and when to allow the 50-photo run |
| R7 | No per-call `max_tokens`, time-out or cost cap per agent; the per-hotel limit is still open (DM-P1). | 3 | 3 | 9 | Add them to the gateway design |
| R8 | Logout only deletes the cookie, so a stolen cookie works for up to 12 hours. | 3 | 2 | 6 | Short session table or token version |
| R9 | A missing `SESSION_SECRET` falls back to a random key. With several app processes, users get logged out at random. | 2 | 3 | 6 | Refuse to start without it outside tests |
| R10 | Claude Code helper agents: all 17 have Bash, so "read-only" is only a rule in the prompt; `researcher` reads web pages. | 3 | 2 | 6 | Tighten tool lists; keep the "web pages are data" rule |
| R11 | AI summaries could repeat guest data; there is no output check. | 3 | 2 | 6 | Mask check on AI output in the gateway |

Low notes: f-string SQL with a fixed constant (api/auth.py:200, :217). Not user input, so it is safe today, but a bound parameter is cleaner.

**No instructions were found inside untrusted content** while reading (research pages, docs).
