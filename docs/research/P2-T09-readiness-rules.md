# P2-T09 — Readiness rule engine R1–R6 with per-hotel settings (plan, simple POC)

**Status:** plan approved by the owner ("1 yes, 2 yes, 3 yes, wait for P2-T08", 2026-12-10). Built 2026-12-10 ("you build"): migration 0008, worker/agents/a04_readiness/rules.py, seed v1; tests in tests/test_readiness_rules.py.
**Depends on:** P2-T08 (room states), which the other session is building. Build starts only after P2-T08 is committed.
**Risk level:** Major (new table + migration, safety rule 3).

## Sources (all in this repo, fetched = opened and read)

| Source | What it says | Read |
|---|---|---|
| docs/PROJECT_PLAN.md §4 lines 71–78 | R1–R6; result is Ready / Not ready + the failed rules; per hotel | fetched |
| docs/ROOM_STATES.md §5 | code only, no AI; per hotel and versioned; each result saves the version used | fetched |
| docs/AGENT_CONTRACTS.md #4 | output Ready / Not ready + failed rules; tests `test_ready_blocked_when_R1_fails` … `R6` | fetched |
| docs/DATA_MODEL.md §3.2 | `readiness_rule_sets`: version, rules (JSON), is_active, effective_from; a change is a new row | fetched |
| docs/PLAN_ISSUES.md PI-17, PI-26 | R6 = restock section of the checklist (open); Admin makes the rule set, Manager changes values (accepted, D-007) | fetched |
| docs/phases/phase-3.md, PHASES.md | checklists, photos (Phase 3), inspections (Phase 4) do not exist yet | fetched |

## What gets built (only this)

1. **One table `readiness_rule_sets`** (migration 0008): hotel_id, version (1, 2, 3 …), rules (JSON, for example `{"R1": true, "R2": false, "R3": true, "R4": true, "R5": true, "R6": true}`), the usual who/when columns.
   - Hotel wall (row-level security) like every other table.
   - UNIQUE(hotel_id, version).
   - **Add only:** the app may add a new version but never change or delete one, so every old result can be traced to its rules.
   - **The newest version is the active one.** Simpler than DATA_MODEL's `is_active` + `effective_from`: no extra columns, no way to have two active sets. (A small change to DATA_MODEL.md; to note there.)
2. **One function** `check_ready(rules, facts)` in `worker/agents/a04_readiness/rules.py` (the folder TRACEABILITY names). Pure code, no database, no AI.
   - `facts` says, for each rule, whether its check passed (for example `{"R1": True, "R2": False, …}`).
   - Returns: `ready` (yes/no), `failed` (list such as `["R2"]`), `version` (the rule-set version used).
   - **Fail safe:** a missing or unclear fact counts as **failed**, never as passed. A rule name it does not know is an error.
3. **One helper** `active_rules(c, hotel_id)` that reads the newest version for that hotel.
4. **Seed:** each of the 2 fake hotels gets version 1 with all six rules on.

## What is NOT in this task (on purpose)

- Reading the real facts (task done, photos, inspection, repairs): those tables come in Phase 3 and 4. Agent #4 (P2-T13) gathers the facts and calls `check_ready`.
- Setting the room to Ready, sending Clean/Inspected to the PMS, the `room_ready` event: P2-T13.
- Screens or API to change the rules (Admin/Manager, PI-26): later.
- "Trusted staff" or "sample checks" for skipping inspection: for now R3 is just on or off per hotel.

## Tests first (they must fail before the code exists)

- `test_ready_blocked_when_R1_fails` … `test_ready_blocked_when_R6_fails`: each rule failing alone → Not ready, that rule named.
- All rules pass → Ready.
- A missing fact → Not ready (fail safe).
- A rule switched off for the hotel is not checked.
- Two hotels with different rule sets → different results for the same facts.
- The version used comes back with the result; a new version is a new row and the old one stays.
- The app cannot change or delete a rule set; hotel A cannot see hotel B's rules (add the table to tests/test_rls.py).
- Migration up / down / up (tests/test_migrations.py).

## Owner's answers (2026-12-10): all three proposals accepted

1. **Which rules may a hotel switch off?** Proposal: only R2 (photos) and R3 (inspection). R1, R4, R5, R6 are always on, so no hotel can make a dirty, broken or out-of-order room "Ready".
2. **Newest version = active** (instead of `is_active` + `effective_from`)? Proposal: yes.
3. **Seed default:** all six rules on for both fake hotels? (Plan §10 decision 7 is still open.) Proposal: yes.
