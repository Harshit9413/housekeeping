# Decisions

Small decisions made by the team. Big ones go to the owner first.

## D-001 — Project folder
- **Context:** The master prompt does not name a folder.
- **Options:** home folder; ~/projects/housekeeping-platform.
- **Choice:** ~/projects/housekeeping-platform (a new git repo).
- **Why:** Kept apart from other projects.
- **Date:** 2026-12-07

## D-002 — context7 is missing
- **Context:** The master prompt says to look up library docs with context7. It is not installed, and the owner chose not to let me install plugins.
- **Options:** wait for it; use official docs, PyPI and npm on the web.
- **Choice:** Use official docs, PyPI and npm pages on the web. Record the version and the date checked.
- **Why:** Same goal (no library calls from memory). Does not block Phase 0.
- **Date:** 2026-12-07

## D-003 — How the project sub-agents run in this session
- **Context:** New files in .claude/agents/ load only when a new Claude Code session starts in the project folder.
- **Options:** restart now; use general-purpose helpers told to follow the agent file.
- **Choice:** In this session, general-purpose helpers follow the matching .claude/agents/<name>.md file. From the next session, the real project agents are used.
- **Why:** No need to stop the work.
- **Date:** 2026-12-07

## D-004 — Sub-agents, not agent teams
- **Context:** Agent teams are experimental and cost more. The master prompt says default to sub-agents.
- **Choice:** Sub-agents.
- **Date:** 2026-12-07

## D-005 — No Ollama install, no speed test
- **Context:** I asked if I should install Ollama (a tool that runs AI models on the laptop) and test how fast it is.
- **Choice:** Owner said no. Do not install it. Do not run a speed test. This step is removed from the plan.
- **Note:** Local AI models can still appear in research as options. Nothing asks the owner to install or test them.
- **Date:** 2026-12-07

## D-006 — Owner accepts the research summary's suggestions
- **Context:** docs/RESEARCH_SUMMARY.md §5 and §6 listed overlaps and conflicts with proposals. Owner said: "follow the summary's suggestions, start step 2 and 4".
- **Choice (accepted):**
  - O1: The lead writes the first CLAUDE.md; docs-writer keeps it current.
  - O2: ai-engineer builds and scores the 50-photo test; qa-engineer checks the result and reports it.
  - O3: lead-reviewer, security-reviewer and qa-engineer can each block a phase; project-manager records it; the owner has the final say.
  - O4: architect writes the PMS adapter contract (in docs/AGENT_CONTRACTS.md); backend-engineer writes the code.
  - O5: PI-05 and P10 are merged into one offline clash rule (in docs/ROOM_STATES.md).
  - X3: seed data has 2 hotels (to test that hotels cannot see each other).
  - X4: browser tests live in `tests/e2e/`, set in the Playwright config.
  - X5: PMS write-back sends all 6 conditions where the PMS supports them (plan §6 lists 4; plan §4 lists 6).
  - X6: "Needs review" = AI score below the threshold **or** a fixed code rule fires.
  - X7: tracing uses our own tables (agent_runs, ai_calls, audit_log), not OpenTelemetry, for the POC.
  - X8: plain SQLAlchemy 2, not SQLModel.
  - X10: "Pickup" has one meaning, written in docs/ROOM_STATES.md.
  - The summary's §1 "copy" list and §2 "avoid" list are the direction for the build.
- **Still open (owner decides):** X1 Redis or Postgres queue; X2 AI provider (Anthropic or local model; a local model is blocked by D-005); X9 book author (A-Q1); the 9 open decisions in plan §10; PI-01…PI-17; P1–P17 in the big report.
- **Note:** docs/PROJECT_PLAN.md is not edited. Where it differs from this decision, this decision wins.
- **Date:** 2026-12-07
