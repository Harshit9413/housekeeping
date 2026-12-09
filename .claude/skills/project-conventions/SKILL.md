---
name: project-conventions
description: House rules for the hotel housekeeping platform repo — folders, file naming, git and commit rules, env config, secrets, and the one-command run (make up / make test / make seed). Use this before creating any file, folder, branch, commit, Makefile target or config value in this project, even for a "quick" change, so the repo stays the same shape everywhere.
---

# Project conventions

Read CLAUDE.md and docs/PROJECT_PLAN.md first. The plan is the source of truth and is never edited. Where docs/DECISIONS.md differs from the plan, the newest decision wins (see D-006).

## Folders (where things go)

| Folder | What lives there |
|---|---|
| `docs/` | Plan, planning docs, PROGRESS / ISSUES / DECISIONS / PLAN_ISSUES |
| `docs/research/` | Research files with sources |
| `docs/phases/phase-N.md` | One file per phase: tasks, what is finished, log |
| `docs/evidence/phase-N/` | Screenshots and TEST_REPORT.md (proof) |
| `logs/phase-N/` | Session logs `YYYY-MM-DD-session.md` |
| `.claude/agents/`, `.claude/skills/` | Project sub-agents and these skills |
| `scripts/` | Small helper scripts (for example `check_phases.py`) |
| `tests/e2e/` | Playwright tests (decision X4; set `testDir` in the Playwright config) |
| `specs/` | Playwright planner output, one `<flow>.md` per flow |

Application folders (backend, web, mock PMS) are set in Phase 1 and written into docs/ARCHITECTURE.md. Do not create them before the owner says "approved". Full detail: docs/ARCHITECTURE.md, docs/TECH_STACK.md.

## Naming

- Python: `snake_case` files and functions, `PascalCase` classes. TypeScript: `PascalCase.tsx` components, `camelCase.ts` helpers.
- Database: plural `snake_case` table names, `<table>_id` foreign keys (see the `database` skill).
- Events: `snake_case` past tense, for example `room_ready`, `repair_requested` (see the `agent-contract` skill).
- Task IDs: `P<phase>-T<two digits>`, for example `P2-T05`. Issue IDs `ISS-001`, decision IDs `D-001`.

## Git

- One branch per phase (`phase-N`), made from main. It joins main only after the owner approves the phase gate (D-013).
- Commit only when the owner asks (D-012). One task per commit when possible. The message says what changed and the task ID: `P2-T05: add readiness rule engine`.
- End every commit message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Push to GitHub only when the owner asks.
- Never commit secrets. Run gitleaks before a push once it is set up.

## Env config and secrets

- All settings come from environment variables. Keep `.env.example` complete, with fake values and a comment per line.
- **Never open, read, print or cat `.env`**, not even masked. If a key must change, ask the owner to edit it.
- Never put secrets, guest IDs or full personal data in logs, tests, commits or docs.
- Tests use fake data only. Never real guest data.

## One-command run (from Phase 1)

| Command | What it must do |
|---|---|
| `make up` | Start everything with Docker Compose from a clean clone |
| `make test` | Run backend tests, then Playwright; non-zero exit on any failure or skip without an issue ID |
| `make seed` | Load fake seed data: **2 hotels** (decision X3), the first with 50 rooms on 3 floors and the staff list from MASTER_PROMPT §10 |

Keep Makefile targets thin: they call Docker Compose or one script. No logic hidden in make.

## Things we never use (D-006, research summary §2)

- AGPL code (for example Ultralytics YOLO, OCA modules, Frappe). Ideas only.
- Redis 8 (licence). If a cache is needed, use Valkey. Redis itself is still **open (X1)**.
- arq (maintenance only). promptfoo (for now).
- Ollama or any local-model install or speed test (D-005).
- Plugin installs without the owner's yes.
- Before copying any code from another project, check its licence and write it in docs/DECISIONS.md.

## Asking vs deciding

Decide small things yourself and record them in docs/DECISIONS.md. Ask the owner only when it costs money, needs an account or key, cannot be undone, or the plan is unclear and a wrong guess wastes a lot of work. Ask at most 3 questions at once, in plain text.

## Related skills

`logging-and-progress` (what to update after a task), `simple-explain` (how to talk to the owner), superpowers `verification-before-completion` (proof before "done").
