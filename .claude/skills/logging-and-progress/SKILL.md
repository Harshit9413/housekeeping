---
name: logging-and-progress
description: Exactly what to write after every task in this housekeeping project — docs/PROGRESS.md, docs/phases/phase-N.md, logs/phase-N/YYYY-MM-DD-session.md, ISSUES and DECISIONS formats (MASTER_PROMPT §13), then run scripts/check_phases.py. Also the in-app logs (agent_runs, ai_calls, audit_log, structlog). Use this at the end of every task, every session, every bug found and every small decision, even if the change was tiny, because the owner tracks the project only through these files.
---

# Logging and progress

Source: MASTER_PROMPT §13, CLAUDE.md, D-006 X7. Formats here are exact. Do not invent new columns.

## After every task (in this order)

1. **docs/PROGRESS.md** — update the task row (status, files, tests, date, notes).
2. **docs/phases/phase-N.md** — update three parts:
   - **Tasks** (the row for this task)
   - **What is finished** (one plain line per finished thing, with proof: file, command or screenshot)
   - **Log** (date + one line of what happened)
3. **logs/phase-N/YYYY-MM-DD-session.md** — add what each agent did this session.
4. **docs/WORK_DIARY.md** — add a row to today's entry (newest day on top; start a new day from the template). Plain words: what was added, how it helps the owner, proof. Update Problems / Waiting on the owner / Next. Never rewrite old days.
5. Run:
   ```
   python3 scripts/check_phases.py
   ```
   Fix anything it reports before going on. Why: it checks the three places agree.
6. Commit only when the owner asks (D-012; see `project-conventions`), then send the Simple Report (see `simple-explain`).

Never mark a task `done` without proof (test output, screenshot, command). Use superpowers `verification-before-completion`.

## docs/PROGRESS.md (exact columns)

```
| Task ID | Phase | Title | Owner agent | Status | Files | Tests | Updated | Notes |
```

Status is one of: `todo`, `doing`, `review`, `done`, `blocked`.
Updated is a date `YYYY-MM-DD`. Notes say why if blocked.

## docs/ISSUES.md (exact columns)

```
| ID | Found by | Where | What happened | Severity | Status | Fix commit |
```

Add a row for every bug, every skipped test, every unfixed security finding. IDs `ISS-001`, `ISS-002` …

## docs/DECISIONS.md (record style)

```
## D-00N — Short title
- **Context:** what made us decide
- **Options:** what we could do
- **Choice:** what we picked
- **Why:** the reason
- **Date:** YYYY-MM-DD
```

Small decisions: record and go on. Big ones (money, accounts, cannot undo, plan unclear): ask the owner first. Plan gaps go to docs/PLAN_ISSUES.md, never into docs/PROJECT_PLAN.md.

## logs/phase-N/YYYY-MM-DD-session.md

One file per day per phase. For each agent that worked:

```
## <agent name>
- Task: P<N>-T<NN> — title
- Did: what it did, in plain words
- Files: changed files
- Result: done / review / blocked (why)
```

Append if the file exists. Never rewrite old entries.

## In-app logs (from Phase 1)

| Where | What |
|---|---|
| `agent_runs` | Each agent run: masked input, output, time, model, tokens, cost, status |
| `ai_calls` | Each AI provider call through the gateway |
| `audit_log` | Each human or system action: who, what, when, why |
| structlog 26.1.0 | JSON lines to stdout for app logs |

Own tables, **no OpenTelemetry** for the POC (D-006 X7).

## Never in any log or doc

Secrets or keys, `.env` content, guest names or IDs, full personal data, ID images, photo bytes. Mask first.

## Phase end

Also write `docs/evidence/phase-N/TEST_REPORT.md` (see `testing-playwright`) and a phase Simple Report. Then stop and wait for the owner's "go".
