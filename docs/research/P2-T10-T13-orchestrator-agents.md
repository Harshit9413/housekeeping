# P2-T10 – P2-T13: the Orchestrator and agents #2, #1, #4 (simplified POC plan)

Status: **simplified plan waiting for owner approval** (2026-12-10). No code has been written yet.

- Owner, first: "2.4 Orchestrator and agents #2, #1, #4 (T10–T13) ready to thid plan".
- Owner, second: review and simplify. "a working demonstration with simple logic and minimum complexity".
- **The owner approved 3 decisions:**
  1. One `tasks` table, with no assignments table.
  2. #4 reads cleaning and inspection results from events for now.
  3. Two database guards.
- **Owner, third: "AI and photo processing also remove this".** 2.4 has no AI and no photos at all: no AI calls, no photo upload, no photo checks, and no photo fact.

## Sources (all inside this repo)

| Source | What it gives | Read |
|---|---|---|
| docs/PROJECT_PLAN.md §5, docs/AGENT_CONTRACTS.md §1, §7, #1, #2, #4 | Only the Orchestrator starts agents, and only #4 sets Ready. The routes and the must-never rules | fetched |
| docs/phases/phase-2.md (2.4 exit) | "Orchestrator routes events; #2 ranks, #1 assigns with a reason; test_only_agent_4_can_set_ready passes" | fetched |
| docs/ROOM_STATES.md §2, §4 | Ready is a step on the board (the task card), not a room condition | fetched |
| db/events.py, db/jobs.py, db/agent_runs.py, db/rooms.py, worker/__main__.py | Already built and reused: `add_event` (same key → saved once), `run_one` (a failed job is undone and marked failed, with no retries), `log_run`, `change_room` | fetched |
| worker/agents/a04_readiness/rules.py (P2-T09, other session) | `check_ready(rule_set, facts)` and `active_rules(c, hotel_id)`. A fact that is missing or not exactly true fails | fetched, not changed |

## 1. Final POC scope

### Migration 0009 (0008 is P2-T09)

- **`tasks` table**, one row per room cleaning:
  - hotel_id, room_id, status, priority, priority_reason, staff_id, assign_reason, created_at, created_by;
  - status is one of `pending`, `assigned`, `ready`, `not_ready`;
  - it has the hotel wall (RLS) and same-hotel links, like every table.
- **Room guard** (closes ISS-028): a plain UPDATE on rooms is refused. Rooms change only through `change_room()`, which writes a history row.
- **Ready guard**: the database refuses `status = 'ready'` on a task unless agent #4 is the one writing it.

### P2-T10 Orchestrator: `worker/orchestrator.py`

It handles the `event.route` job that every new event already makes, using a fixed table of routes in code:

| Event | Room change (by the Orchestrator, PI-02 / PI-18) | Agents it runs |
|---|---|---|
| `checkout` | vacant + dirty | #2, then #1 |
| `cleaning_done` | clean | #4 |
| `inspection_passed` | inspected | #4 |
| anything else | none | none |

- After each agent, one `log_run` call (agent_runs).
- If an agent fails, the whole job is undone and marked failed. The job queue already does this.

### P2-T11 Agent #2 Cleaning Priority: `worker/agents/a02_priority.py`

- On checkout it makes **one** `pending` task for the room and gives it a priority with a reason:
  - 1 = "early arrival" or "VIP";
  - 2 = "departure";
  - 3 = "late checkout".
- One small pure function with no database inside, so it is easy to test.

### P2-T12 Agent #1 Room Assignment: `worker/agents/a01_assignment.py`

- It gives the new `pending` task to a cleaner, with a reason.
- Who can get it: a cleaner with a shift today that is not `absent`, who is under their `max_credits_per_shift` (1 task = 1 credit until PI-15). A cleaner with no limit set gets no work.
- It picks the cleaner with the fewest tasks today. The reason looks like "fewest tasks today: 2 of 8".
- It only touches the new task, so a task that is already assigned is never moved.
- If nobody is free, the task stays `pending` and the run is `needs_review` ("no cleaner free").
- When several tasks wait, #1 serves the best priority first, then the lower floor, then the lower room number.

### P2-T13 Agent #4 Room Readiness: `worker/agents/a04_readiness/agent.py`

- I add only this one file to P2-T09's folder.
- It reads the task with a row lock, then gathers 5 facts (no photo fact):

| Rule | Fact in Phase 2 |
|---|---|
| R1 checklist, R6 restock | `checklist_ok`, `restock_ok` in this task's `cleaning_done` event |
| R2 photos | **not gathered** (no photo processing). R2 is a rule a hotel may switch off (P2-T09). If a hotel has R2 on, the room is "not ready (R2)": safe, never a false Ready |
| R3 inspection | this task has an `inspection_passed` event |
| R4 no open repair | no `repair_requested` event for the room since the task was made |
| R5 not blocked | room condition is not out_of_order / out_of_service |

- The tests use a rule set with R2 off. Note: P2-T09's demo data (db/seed.py, not my file) has R2 on.
- It calls `active_rules` and `check_ready` from P2-T09. A missing fact fails, so the result is never a false Ready.
- Ready → task `ready` + the `room_ready` event (key = task + rule-set version, so it is sent once).
- Not ready → task `not_ready`. The failed rules go into the agent_runs log.
- If the hotel has inspection on, `cleaning_done` gives "not ready (R3)". Then `inspection_passed` runs #4 again and gives Ready.

### Tests (real PostgreSQL, no AI): 11 tests

- Orchestrator:
  - the full demo: checkout → task made, ranked and assigned → cleaning_done → inspection_passed → task `ready`, with the room history and the agent_runs rows checked;
  - the same event twice → the agents run once;
  - an unknown event → nothing happens.
- #2: the priority order and reasons (one table-style test).
- #1:
  - `test_assignment_never_exceeds_limit`;
  - `test_assignment_skips_absent_staff`;
  - `test_assignment_does_not_move_room_in_cleaning_without_ok`.
- #4:
  - `test_only_agent_4_can_set_ready`;
  - `test_ready_twice_same_event_once`;
  - one not-ready test that names the failed rule.
- Guards: a plain UPDATE on rooms is refused.
- The existing migration and hotel-wall tests get `tasks` added.

## 2. Review of every feature in the first plan

| Feature (first plan) | Class | Final plan |
|---|---|---|
| `tasks` table + hotel wall | Required | Kept (decision 1) |
| Columns task_date, cleaning_type | Unnecessary | Removed. `created_at` gives the day. Phase 2 makes departure tasks only |
| Status `cleaning`, `inspecting` | Unnecessary | Removed. Nothing in this demo waits in those steps |
| Room guard, Ready guard | Required | Kept (decision 3) |
| Routes for checkout, cleaning_done, inspection_passed | Required | Kept. The room changes stay with the Orchestrator because accepted decisions PI-02 and PI-18 give them to it |
| Route `cleaning_started` | Unnecessary | Removed |
| "If inspection is off, run #4, else wait" branch | Optional | Simplified: always run #4. The P2-T09 rules already handle inspection on or off |
| `run_agent` helper with its own save point, error log row and "skip if it already ran" | Unnecessary | Removed. The job queue already undoes a failed job, and a duplicate event makes no job (P2-T06) |
| #2 re-ranks the whole day's list | Optional | Simplified: one task gets one priority number + reason |
| #2 DND / refused and "missing data" handling | Unnecessary now | Moved to Phase 3. Phase 2 only cleans rooms after checkout (empty rooms), and the room flags cannot be blank |
| #1 home-floor preference | Optional | Removed. "Fewest tasks" is enough for a demo |
| #1 `task_assigned` event | Unnecessary now | Removed. Nothing listens to it yet, and the run log holds the reason. It comes back with the screens (Phase 3) |
| #1 limit, absent staff, never move a task | Required | Kept (must-never rules) |
| Seed: today's shifts and limits | Unnecessary now | Removed. Tests make their own fake staff. P2-T09 is also changing db/seed.py |
| #4 locks room and task | Optional | Simplified: one row lock on the task |
| #4 R4 "requested without a matching done" | Optional | Simplified: any repair request since the task was made → not ready (fail safe) |
| #4 `room_not_ready` event | Unnecessary now | Removed. The task says `not_ready` and the log names the rules |
| #4 `room_ready` event + same-once key | Required | Kept |
| #4 photo fact (`photos_ok` from the event) | Unnecessary | Removed (owner). R2 is off in the tests; with R2 on, the answer is "not ready (R2)" |
| Any AI | Unnecessary | Removed (owner). Nothing in 2.4 calls an AI model |

**Stays out (later phases):**
- ~~rework and `test_rework_goes_to_same_cleaner` (Phase 4)~~ moved into Phase 2 by D-025 (see §4);
- the loop guard;
- the real checklist, inspection and repair tables;
- photos and photo checks of any kind;
- room credits (PI-15);
- sending states to the hotel system;
- "Serviced" for stayovers (PI-03);
- screens;
- triggers at start of shift and on absence;
- AI.

## 3. Order of work

1. P2-T10 (migration 0009 + Orchestrator).
2. P2-T11.
3. P2-T12.
4. P2-T13 (only after P2-T09 is finished).
5. QA Army.
6. One report for 2.4.

## 4. Changes from D-025 (owner, 2026-12-10)

These win over sections 1–3 where they differ.

1. **Failed inspection (rework).** New fixed route: `inspection_failed` → room back to dirty → #1 gives the same task back to the same cleaner (status `assigned`, reason "rework after failed inspection"). If that cleaner is off shift or absent, #1 makes its normal choice and says so in the reason. Built in P2-T10 (route) and P2-T12 (#1). Test: `test_rework_goes_to_same_cleaner`.
2. **#4 reads only the newest work.** Only the newest `cleaning_done` and the newest inspection event of the task count. An inspection older than the newest `cleaning_done` does not count.
3. **R4 (open repair).** "A `repair_requested` event for the room with no later `repair_done` event" (was: "since the task was made"). Read from the existing `events_outbox` table. No new table or screen. A test adds the event with `add_event()` and proves "Not ready (R4)".
4. **R5 (room blocked).** Read from the real `rooms.condition` column (`out_of_order` / `out_of_service`). A test sets it with `change_room()` and proves "Not ready (R5)".
5. **Checkout guard.** The checkout route sets the room vacant, and dirty only if it is not `out_of_order` or `out_of_service`. A checkout never hides a block.
6. **R2 off for the demo.** The seed adds rule-set version 2 with R2 off for both demo hotels. Version 1 stays as it is (add-only, D-024). An already-seeded local database needs the new version added (ISS-030 note). R3 stays on.
7. **Migration 0009** holds the `tasks` table, the Ready guard and the room guard (closes ISS-028). Migrations 0001–0008 are not changed.
8. **Proof (P2-T14):** checkout → priority → assigned with a reason → Finish → Fail → same cleaner → Finish → Pass → Ready.
