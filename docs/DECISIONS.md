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
