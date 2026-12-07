# Research: example sub-agent files (for task P0-T03)

Date read: 2026-12-07. Read by: project-manager. Purpose: get checklist ideas for our 12 agents in .claude/agents/.

Nothing was installed. The files were downloaded as plain text and read only. No long passages were copied; the ideas below are rewritten in our own words.

## Licences

| Repo | Licence | Licence file |
|---|---|---|
| VoltAgent/awesome-claude-code-subagents | MIT, "Copyright (c) 2025 VoltAgent" | https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/LICENSE |
| wshobson/agents | MIT, "Copyright (c) 2024 Seth Hobson" | https://github.com/wshobson/agents/blob/main/LICENSE |

MIT lets us reuse ideas freely. We copied no text, so no notice is needed in our files.

## Files read and what we borrowed

| File (URL) | Ideas borrowed (rewritten) | Used in |
|---|---|---|
| VoltAgent `fastapi-developer.md` — https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/02-language-specialists/fastapi-developer.md | Define Pydantic models first; async database sessions; Alembic; tests with dependency overrides; multi-tenancy check | backend-engineer |
| VoltAgent `postgres-pro.md` — https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/05-data-ai/postgres-pro.md | Read EXPLAIN before tuning; add an index only for a real query; row-level security as an option; audit logging | database-engineer |
| VoltAgent `qa-expert.md` — https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/04-quality-security/qa-expert.md | Start from risks; exploratory, accessibility and language testing; bug severity and root cause; exit criteria | qa-engineer |
| VoltAgent `react-specialist.md` — https://github.com/VoltAgent/awesome-claude-code-subagents/blob/main/categories/02-language-specialists/react-specialist.md | TypeScript strict mode; accessibility; error handling | frontend-engineer |
| wshobson `fastapi-pro.md` — https://github.com/wshobson/agents/blob/main/plugins/python-development/agents/fastapi-pro.md | Contracts first; validate input; test edge cases; config from environment | backend-engineer, devops-engineer |
| wshobson `security-auditor.md` — https://github.com/wshobson/agents/blob/main/plugins/comprehensive-review/agents/security-auditor.md | OWASP Top 10; least privilege and roles; validate at every layer; fail safely without leaking details; secrets checks; privacy by design; practical fixes | security-reviewer |
| wshobson `frontend-developer.md` — https://github.com/wshobson/agents/blob/main/plugins/frontend-mobile-development/agents/frontend-developer.md | Loading and error states on every screen; accessibility from the start; responsive layout | frontend-engineer |

## What we did not copy (and why)

- Fixed number targets like "coverage over 90%" or exact response times: not from our plan, so they would be invented facts.
- A made-up JSON "context manager" message format some examples use: Claude Code does not have it.
- Long keyword lists: they make agent files long without helping.

## What our files add that the examples did not have

From our own plan and master prompt, not from the examples: the 4 safety rules, the must-never lists, the phase gate, P1–P17 as "to decide", the ₹0 budget, plugin fallbacks, and the Simple Report format.
