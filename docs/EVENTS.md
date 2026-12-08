# Events

Date: 2026-12-07. Written in easy words.

**Source:** docs/PROJECT_PLAN.md §5 and §6, research B (PMS link), research C (agent design), docs/DECISIONS.md (D-006).
An **event** is a short message that says "something happened" (for example: a guest checked out).
Events named in the plan are marked **Plan**. Any other event is a **Proposal — to decide** with the place it comes from.

## 1. The main rule

- **Only the Orchestrator** (the code that runs the flow) reads agent events and starts agents.
- Agents **never** call each other. Each agent has one input and one output (a result, or an error with a reason).
- When more work must follow, the agent **returns an event**. The Orchestrator decides what happens next.
- The same event twice must **never** cause double work. Each event has an **idempotency key** (a unique label; if we see the same label again, we skip it).
- Events are saved in an **outbox** (a table written in the same database step as the change). So an event is never lost, and never sent for a change that did not happen (research C §3). The outbox may send an event more than once, so the key above is needed.

Names use `snake_case` (small letters joined with `_`). PMS events start with `pms.`.

## 2. PMS events (from the PMS adapter or the mock PMS)

Producer: the **PMS adapter** (code that turns each PMS's message into our standard event) or the **mock PMS** (a fake PMS for tests).
Consumer: **Orchestrator**.
Idempotency key: the PMS's own event ID (`event_id`). If the PMS gives none, use `pms + type + reservation_or_room_id + occurred_at`.
Every PMS event carries `event_id`, `occurred_at` (the PMS time) and `room_version` where possible (research B §5). Older news is dropped by `occurred_at`/version (B-Q5).

| Event | Status | Payload (main fields) | What follows |
|---|---|---|---|
| `pms.checkout` | Plan (§5 main flow) | hotel_id, room_id, reservation_ref, occurred_at | Room → Dirty (PI-02); #2 Priority; task made |
| `pms.checkin` | Proposal — to decide (B-Q6) | hotel_id, room_id, reservation_ref, occurred_at | Occupancy update |
| `pms.arrival_expected` | Proposal — to decide (research B mock "arrival") | hotel_id, room_id, arrival_time, occurred_at | #2 Priority may move the room up |
| `pms.room_move` | Proposal — to decide (B-Q6) | hotel_id, from_room_id, to_room_id, occurred_at | Both rooms updated; DND/MUR cleared (research A) |
| `pms.late_checkout` | Proposal — to decide (B-Q6) | hotel_id, room_id, new_departure_time, occurred_at | #2 Priority re-orders |
| `pms.dnd_on` / `pms.dnd_off` | Proposal — to decide (research B mock) | hotel_id, room_id, occurred_at | Flag set or cleared |
| `pms.condition_changed` | Proposal — to decide (research B §2.4) | hotel_id, room_id, new_condition, source, occurred_at | Ignore if it is our own echo; else record and flag a mismatch |
| `pms.room_blocked` / `pms.room_unblocked` | Proposal — to decide (research B §2.4) | hotel_id, room_id, kind (OOO/OOS), until, occurred_at | Room condition updated |

Which real PMS message becomes which event: research B §2.4 (for example Cloudbeds `reservation/status_changed` → `checked_out`, Apaleo `reservation/checked-out`). Many are **not verified** yet.

## 3. App and agent events

Consumer for all of them: **Orchestrator** (the only consumer of agent events).
Default idempotency key (**Proposal — to decide**): `event_name + hotel_id + room_id + task_id (or other main ID) + version`.

| Event | Status | Producer | Payload (main fields) | Idempotency key | What the Orchestrator does next |
|---|---|---|---|---|---|
| `task_assigned` | Proposal — to decide (plan §5 #1 output) | #1 Room Assignment | hotel_id, task_id, room_id, staff_id, cleaning_type | task_id + staff_id + task version | Board and phone update |
| `cleaning_started` | Proposal — to decide (board flow §4) | Staff app via API | hotel_id, task_id, room_id, staff_id, action_time, seen_version | task_id + "started" + seen_version | Board → Cleaning |
| `cleaning_paused` | Proposal — to decide (board side state) | Staff app via API | hotel_id, task_id, reason, action_time, seen_version | task_id + "paused" + seen_version | Board → Paused |
| `cleaning_done` | Proposal — to decide (board flow §4) | Staff app via API | hotel_id, task_id, room_id, checklist_ids, photo_refs, action_time, seen_version | task_id + "done" + seen_version | Room → Clean and write Clean to the PMS (**Proposal — to decide PI-18**); start #3 Inspection (or #4 if inspection skipped) |
| `inspection_passed` | Proposal — to decide (plan §5 #3 Pass) | #3 Room Inspection | hotel_id, task_id, room_id, score, rules_fired | task_id + inspection_id | Room → Inspected and write Inspected to the PMS (**Proposal — to decide PI-18**); start #4 Readiness |
| `inspection_failed` | **Plan** (§5) | #3 Room Inspection | hotel_id, task_id, room_id, reasons | task_id + inspection_id | Rework: the same task goes back to the same cleaner with the failed items listed; the supervisor may reassign (**Proposal — to decide PI-21**); start #1 |
| `inspection_needs_review` | Proposal — to decide (plan §5 "Needs review"; X6) | #3 Room Inspection | hotel_id, task_id, score, rules_fired | task_id + inspection_id | Ask the supervisor |
| `damage_reported` | Proposal — to decide (plan §5 #5 input) | Staff app via API | hotel_id, room_id, staff_id, photo_refs, note_or_voice_ref | report_id | Start #5 Damage Triage |
| `repair_requested` | **Plan** (§5) | #5 Damage Triage (or staff intake) | hotel_id, room_id, issue_id, severity, blocks_room | issue_id | Start #6 Maintenance |
| `room_blocked` | Proposal — to decide (PI-02; plan §5 #6 "request block") | #6 Maintenance, or the API when Maintenance (or a Manager) asks for a block: `POST /rooms/{id}/block-request` (plan §3, §7.5; docs/API_SPEC.md). Which of the two writes the event: Proposal — to decide | hotel_id, room_id, issue_id, kind (OOO/OOS), expected_end (B-Q3) | issue_id + "block" | Room → Out of order or Out of service, by `kind`: a repair that stops sale → OOO, a short block → OOS (**Proposal — to decide PI-22**); write to PMS (PI-18) |
| `repair_done` | **Plan** (§5) | #6 Maintenance | hotel_id, room_id, issue_id, evidence_ref (or approval_id) | issue_id + "done" | Room → Dirty (PI-02); new cleaning task. Write Dirty to the PMS? Plan §6 lists Dirty for write-back, but the PI-18 proposal list leaves it out (**to decide in PI-18**) |
| `room_ready` | **Plan** (§5) | #4 Room Readiness **only** | hotel_id, room_id, task_id, rule_set_version, pms_condition (Clean/Inspected) | room_id + task_id + rule_set_version | Write to PMS; update all screens |
| `room_not_ready` | Proposal — to decide | #4 Room Readiness | hotel_id, room_id, failed_rules | room_id + task_id + rule_set_version | Show failed rules on the board |
| `linen_delivered` | **Plan** (§5) | #9 Laundry (only with a handover record) | hotel_id, batch_id, items, handover_id | batch_id + handover_id | Start #7 Linen Inventory |
| `supply_requested` | Proposal — to decide (plan §5 #8) | Staff app via API | hotel_id, item, qty, staff_id | request_id | Start #8 Cleaning Supplies |
| `item_found` | Proposal — to decide (plan §5 #11 input) | Staff app via API | hotel_id, room_id, photo_refs, note | found_item_id | Start #11 Lost and Found |
| `loss_reported` | Proposal — to decide (plan §5 #11 input) | Front Desk / Manager via API | hotel_id, description (masked) | loss_report_id | Start #11 match |
| `rush_requested` | Proposal — to decide (PI-06) | Front Desk (plan §3), Manager (plan §3: "everything") or Supervisor (docs/PERMISSIONS.md row 2, Proposal) via API | hotel_id, room_id, reason | room_id + request_id | Start #2 Priority |
| `pms_writeback_failed` | Proposal — to decide (research B §5 "failed" list) | Write-back worker | hotel_id, room_id, outbox_id, last_error | outbox_id | Show to the supervisor. Stored on the outbox row (docs/DATA_MODEL.md, **Proposal — to decide DM-P10**) |

## 4. Main flow (plan §5)

```mermaid
sequenceDiagram
    participant PMS
    participant O as Orchestrator
    participant A2 as #2 Priority
    participant A1 as #1 Assignment
    participant C as Cleaner phone
    participant A3 as #3 Inspection
    participant A4 as #4 Readiness
    PMS->>O: pms.checkout
    O->>A2: rank rooms
    A2-->>O: priority list
    O->>A1: assign
    A1-->>O: task_assigned
    C->>O: cleaning_started / cleaning_done
    O->>A3: check photos and checklist
    alt fail
        A3-->>O: inspection_failed
        O->>A1: rework task
    else pass
        A3-->>O: inspection_passed
        O->>A4: check R1–R6
        A4-->>O: room_ready
        O->>PMS: write Clean or Inspected (with retries)
    end
```

## 5. Write-back to the PMS (outgoing)

- Each write goes into the outbox in the same database step as the change. A worker sends it with retries (research B §5).
- Each call carries an **Idempotency-Key** so a retry does not change things twice.
- Failure handling (research B §5): timeout → retry with the same key; 5xx → wait and retry with growing waits plus a little randomness, then alert (research B gives 1/2/4/8/16 s as an example; exact waits and max tries: **Proposal — to decide AC-P2**, docs/AGENT_CONTRACTS.md); 429 → wait the retry-after time; 401 → refresh login once; 400 → no retry, use the fallback.
- After the last failure the item goes to a "failed" list the supervisor sees (`pms_writeback_failed`).

## 6. Open points

- Every event marked "Proposal — to decide" above.
- PI-18: who sets Clean and Inspected, and which changes are written back to the PMS (incl. Dirty after `repair_done`).
- PI-21: rework after a failed inspection.
- PI-22: Out of order vs Out of service for `room_blocked`.
- AC-P2: retry wait times and max tries.
- B-Q6: room move and late checkout events (many PMS messages not verified).
- The exact idempotency key format.
- B-Q3: expected end time for an OOO block.
