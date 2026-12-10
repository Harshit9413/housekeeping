# P2-T08 — Room states: occupancy, condition, flags, history: plan (simple POC)

Date: 2026-12-10 · Risk: Major (database, migration) · Status: **approved by owner 2026-12-10** (owner: "2.3 Room states and rules  ok you continue on this and not make this more complex his"). Built: see docs/evidence/phase-2/P2-T08-qa-report.md

Sources: docs/ROOM_STATES.md §1 and §3.2, docs/DATA_MODEL.md §2 rules 3 and 5 and §3.2 (rooms, room_status_history), plan §4 and §1 rule 4, D-016 (rooms never deleted by the app).
No new web research: this is our own table design, already described in ROOM_STATES.md and DATA_MODEL.md.

## What gets built

1. **New columns on `rooms`** (migration 0007). Each one has a fixed list of allowed values (a CHECK rule), so nothing unknown can be saved:
   - `occupancy`: `vacant`, `occupied`, `due_out`, `arrival_today`. Default `vacant`. (ROOM_STATES §1.1)
   - `condition`: `dirty`, `pickup`, `clean`, `inspected`, `out_of_order`, `out_of_service`. Default `dirty`. (ROOM_STATES §1.2)
   - 6 yes/no flags, default "no": `dnd`, `refused_service`, `make_up_room`, `late_checkout`, `early_arrival`, `vip`. (ROOM_STATES §1.3)
   - "Ready" is **not** a condition value. Only agent #4 decides Ready (P2-T13), so the database refuses `ready` here.
   - The 50 + 5 demo rooms get the defaults (vacant, dirty, no flags). The seed does not change.
2. **New table `room_status_history`** (append-only: rows are only added, never changed or deleted):
   - room, from/to condition, from/to occupancy, who changed it (`user` / `agent` / `orchestrator` / `pms` + a name), why (reason, must not be empty), the event it came from (optional).
   - The room and the event must be in the same hotel (same-hotel link, like agent_runs).
   - Hotel wall (forced). The app login `hk_app` may only **read and add** rows: no change, no delete.
3. **One helper** `db/rooms.py` `change_room(c, hotel_id, room_id, by_type, by, reason, event_id=None, **changes)`:
   - Locks the room row, saves the changes, adds 1 to `version`, and writes **one history row in the same step**. If one fails, neither is saved.
   - A flag change also writes a history row (condition and occupancy stay the same; the reason says which flag).

## Not built (add later when a task needs it)

- `board_state` (Pending → Assigned → …): it belongs to cleaning tasks, which come with P2-T10..T13. Its values are still partly open (PI-01).
- Who may set which condition (PI-02, PI-18) and "only #4 sets Ready": P2-T10 and P2-T13.
- Readiness rules R1–R6: P2-T09.
- A "retired room" flag (an old code comment in 0003 mentions it; no plan line needs it yet).
- The offline clash rule (ROOM_STATES §7): Phase 3.
- No API endpoint and no screen.

## Tests first (tests/test_room_states.py)

- A new room is vacant, dirty, no flags.
- A bad occupancy, a bad condition, or `ready` → refused by the database.
- `change_room` → room changed, version + 1, one history row with from/to, who and why.
- A flag change (DND on) → flag saved and a history row.
- Change undone (rolled back) → no room change and no history row.
- Empty reason or bad `changed_by_type` → refused.
- `hk_app` cannot change or delete a history row.
- Hotel A cannot see hotel B's history; a history row cannot point to a room of another hotel.
- `room_status_history` added to the table lists in tests/test_rls.py and tests/test_migrations.py (migration up/down/up).

## Files

New: db/migrations/versions/0007_room_states.py, db/rooms.py, tests/test_room_states.py.
Changed: db/models.py (Room columns + RoomStatusHistory model), tests/test_rls.py and tests/test_migrations.py (table lists), tracking docs.

## Clash with the other session (please read)

Another Claude session is working on P2-T06/P2-T07 in this same folder. It owns migration 0006 and is editing db/models.py, tests/test_rls.py and tests/test_migrations.py.
- My migration 0007 must come after its 0006. If 0006 is renamed or dropped, I must fix my link.
- I will touch those 3 shared files only with small exact edits, after reading them again just before editing.
- Safer: I build P2-T08 after the other session has finished P2-T06/P2-T07.
