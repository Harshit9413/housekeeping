# Agent Contracts

Date: 2026-12-07. Written in easy words. Owner of this file: architect.

**Sources:** docs/PROJECT_PLAN.md §1, §4, §5; MASTER_PROMPT §14; docs/DECISIONS.md (D-006: O4, X5, X6); docs/PLAN_ISSUES.md; research B (PMS), C (agent design), D (backend), E (AI); docs/EVENTS.md (event names); docs/ROOM_STATES.md (states, R1–R6, PMS mapping).

Words used: *contract* = the fixed promise of what an agent takes in and gives back. *Event* = a short "something happened" message (list in docs/EVENTS.md). *Idempotent* = running it twice with the same input does no extra work. *LLM* = a text AI model. *Vision* = an AI model that looks at photos. *Embedding* = a list of numbers that stands for the meaning of a text.

**Event names here must match docs/EVENTS.md.** If they differ, docs/EVENTS.md wins and this file is fixed.

---

## 1. Shared rules for all 12 agents (plan §5, MASTER_PROMPT §14)

1. **Only the Orchestrator starts an agent.** Agents never call each other.
2. **One input, one output.** The output is a result, or an error with a reason.
3. **Agents return events.** They do not send them. The Orchestrator saves them in the outbox and decides what runs next.
4. **Each agent changes only its own data.** Only #4 Room Readiness sets Ready. Other room conditions are set by the Orchestrator from events (**Proposal — to decide PI-02**; Clean and Inspected: PI-18 accepted, D-007; docs/ROOM_STATES.md §3.2).
5. **Every run is logged** in `agent_runs`: input ID, result or error, time, model, tokens, cost. Personal data is masked. (P2-T07 built a simple POC: input ID, status, output, short error reason, start and finish time; model, tokens and cost come later in `ai_calls`, P4-T01.)
6. **Idempotent.** The same event twice does no double work (UNIQUE on `agent_runs (hotel_id, agent_name, input_event_id)`; `processed_events`, DM-P6).
7. **"Needs review" instead of a guess.** See §3.
8. **No AI provider calls from an agent.** All AI goes through the **AI gateway** (one module that calls the provider, writes `ai_calls`, caches answers and checks the hotel's AI limit). (MASTER_PROMPT §14; research E §8.)
9. **AI never decides.** AI never sets a room status, a number, a stock level or a decision (plan §1 rule 1). AI output is checked by code against a fixed JSON shape first.
10. **Never auto-approve.** Sensitive actions wait for a person (plan §1 rule 2; §4 below).
11. **PMS write-back only from status events.** No agent writes to the PMS (MASTER_PROMPT §14; §5 below).
12. **Loop guard:** every event carries `causation_id` and `hop_count`. Above a limit the chain stops and is shown to the supervisor (research C). The limit number is **Proposal — to decide AC-P1**.

---

## 2. Common input and output format

### 2.1 Input (from the Orchestrator)

```json
{
  "event_id": "uuid",
  "event_name": "cleaning_done",
  "hotel_id": "uuid",
  "occurred_at": "2026-12-07T09:30:00Z",
  "causation_id": "uuid of the event that caused this one",
  "correlation_id": "uuid of the whole flow",
  "hop_count": 3,
  "payload": { "...": "see docs/EVENTS.md" }
}
```

### 2.2 Output: success

```json
{
  "status": "ok",
  "result": { "...": "agent-specific, see §6" },
  "events": [ { "event_name": "room_ready", "payload": { } } ],
  "reasons": ["R1 ok", "R2 ok", "..."]
}
```

### 2.3 Output: needs review

Same as success, but `"status": "needs_review"` and `"review_reasons": ["required_photo_missing", "..."]`. A person must look before anything final happens.

### 2.4 Output: error (common error format)

```json
{
  "status": "error",
  "error": {
    "code": "VALIDATION_FAILED",
    "reason": "Plain words: what went wrong",
    "retryable": false,
    "details": { }
  },
  "events": []
}
```

| Code | Meaning | Retryable |
|---|---|---|
| `VALIDATION_FAILED` | Input or AI answer does not match the fixed shape | No |
| `NOT_FOUND` | Room, task or item does not exist in this hotel | No |
| `VERSION_CONFLICT` | Someone changed the row first (`rooms.version` check, research C) | Yes (re-read, run again) |
| `RULE_BLOCKED` | A must-never rule stopped the action | No |
| `AI_UNAVAILABLE` | AI gateway timed out or the provider is down (circuit breaker open) | Yes |
| `AI_LIMIT_REACHED` | The hotel's daily AI limit is used up (DM-P1) | No — becomes Needs review |
| `LOOP_LIMIT` | `hop_count` above the limit (AC-P1) | No |
| `INTERNAL` | Unknown bug | Yes, then `dead` |

A duplicate input is **not** an error. The agent returns the earlier result and does nothing new.

**Retries:** one retry layer only (the job runner), never retries inside the agent as well (research C). Wait times and the max number of tries: **Proposal — to decide AC-P2**.

---

## 3. "Needs review" (X6 — accepted, D-006)

**Needs review = the AI score is below the hotel's threshold OR a fixed code rule fires.**

Code rules that force Needs review (research C, own recommendation):
1. The AI answer fails the JSON shape check.
2. A required photo is missing.
3. The AI itself answers `needs_review`.
4. A person is seen in a photo (PI-11, Proposal).
5. The answer clashes with other data (for example: AI says "clean" but a must-do item is unticked).
6. The hotel's AI limit is reached (DM-P1).

The threshold number is a hotel setting. The default value is **Proposal — to decide AC-P3**.

---

## 4. Two-person rule (approver ≠ requester)

Source: summary §1 item 6 (accepted direction, D-006); NIST "separation of duty".

- The person who approves can **never** be the person who asked. The database enforces this: `approvals` has `CHECK (decided_by <> requested_by)`.
- It applies to:
  - **Inspection overrides.** Who reviews, and whether it is before or after the override takes effect, is **Proposal — to decide PI-07** (proposal: the supervisor's override works at once with a reason; the manager reviews it afterwards in the inbox; the reviewer must be a different person).
  - **Closing a repair without evidence** (where the hotel requires evidence). Approver: manager, **Proposal — to decide PI-08**.
- The other approvals (guest charges, lost-item returns, purchase orders) use the same `approvals` table and the same check.
- Test: `test_approver_cannot_be_requester` — one user tries to approve their own request → rejected by the database and by the API.

---

## 5. PMS adapter contract (O4 — accepted, D-006)

**Ownership:** the architect writes this contract. The backend-engineer writes the code.

The PMS adapter is not one of the 12 agents. It is the only code that talks to a PMS (the hotel's main booking system). One adapter per PMS kind, all with the same 4 functions.

### 5.1 Inbound: webhook (a message the PMS pushes to us)

Order of steps (research D, own recommendation):
1. Check the **signature over the raw body** and the **timestamp** (max age: **Proposal — to decide AC-P5**; research D suggests 5 minutes, the spec gives no number). Fail → `401`.
   - Standard Webhooks headers where the PMS uses them: `webhook-id`, `webhook-timestamp`, `webhook-signature`.
   - Each PMS signs in its own way. Apaleo's signing is **not verified** (B-Q11).
2. Insert into `pms_events` with `UNIQUE(hotel_id, pms_source, external_event_id)` and `ON CONFLICT DO NOTHING` (DM-P5, Proposal).
3. In the **same transaction**, add an outbox row (or job) with the standard event (`pms.checkout`, …, see docs/EVENTS.md §2).
4. Reply `200` fast. A duplicate also gets `200`. (Mews needs an answer within 5 s; Cloudbeds may treat slower than about 2 s as failed — research B.)

### 5.2 Inbound: catch-up poll

- Webhooks can be lost or come out of order, so the adapter also **asks the PMS what changed** on a timer (research B; summary §1 item 3).
- Poll results go through the same steps 2–3 (same dedupe key), so a change seen by both webhook and poll is handled once.
- Older news is dropped by `occurred_at` / room version (B-Q5).
- Poll interval: **Proposal — to decide AC-P4**.

### 5.3 Dedupe key

- `(hotel_id, pms_source, external_event_id)`.
- If the PMS gives no event ID: `pms + type + reservation_or_room_id + occurred_at` (docs/EVENTS.md §2).
- Our own change coming back from the PMS (an "echo") is ignored (docs/ROOM_STATES.md §6).

### 5.4 Outbound: write-back

- Triggered **only** by status events from the outbox. No agent calls the adapter.
- Which events cause a write-back (**PI-18, accepted D-007**): `room_ready` (Clean or Inspected), `cleaning_done` (Clean), `inspection_passed` (Inspected), `room_blocked` (Out of order or Out of service — PI-22, D-007). Plan §6 also lists **Dirty**: X5 (D-006) still applies, so our own Dirty (rework, `repair_done`) is sent where the PMS supports it (D-007 note; the owner can change this). The PMS's own automatic Dirty is never answered (B-Q7, below).
- Sends **all 6 conditions where the PMS supports them** (X5, D-006).
- What each condition is called in each PMS: **the mapping table in docs/ROOM_STATES.md §6**. Not repeated here.
- Clean or Inspected for Ready: hotel setting (plan §4). If inspection was skipped, always send **Clean** (**Proposal — to decide PI-04**).
- Each call carries an Idempotency-Key.
- **Retries:** timeout → retry with the same key; 5xx → wait and retry with growing waits plus a little randomness (research B example: 1/2/4/8/16 s; exact waits and max tries: **Proposal — to decide AC-P2**); 429 → wait the retry-after time; 401 → refresh login once; 400 → no retry (research B §5; docs/EVENTS.md §5).
- **Before a retry, read the PMS status first.** If it already shows our value, stop (research C).
- One **circuit breaker** (stop calling for a while after many failures) per outside service (research C).
- After the last failure: `pms_writeback_failed`, shown to the supervisor. Where it is stored: docs/DATA_MODEL.md `events_outbox` (**Proposal — to decide DM-P10**).
- Do not answer a PMS's own automatic "dirty" change with another write (no loops, B-Q7).

### 5.5 The 4 adapter functions

| Function | Input | Output |
|---|---|---|
| `verify_webhook(raw_body, headers)` | raw bytes + headers | ok, or reject (401) |
| `to_standard_events(pms_payload)` | one PMS message | list of standard `pms.*` events, or error `VALIDATION_FAILED` |
| `poll_changes(since)` | last poll time | list of standard `pms.*` events |
| `write_condition(room, condition, idempotency_key)` | room + one of the 6 conditions | `ok` / retryable error / permanent error |

### 5.6 Mock PMS

- A small fake PMS used in tests and the demo (plan §9 "mock PMS").
- It can: send signed webhooks; send the **same webhook twice**; send them **out of order**; **drop** one (so the poll must catch it); answer write-backs with 200, 429, 500 or a timeout; and record every write-back it gets.
- Tests: `test_duplicate_webhook_handled_once`, `test_lost_webhook_caught_by_poll`, `test_bad_signature_401`, `test_writeback_retries_then_reads_status`, `test_echo_ignored`.
- First real PMS test system: Apaleo is **Proposal — to decide (P7)**. OHIP is avoided (costs money).

---

## 6. The 12 agents

**Cost per run:** code-only agents cost **₹0**. For AI agents the cost **depends on X2** (AI provider — open: Anthropic is paid; a local model is blocked by D-005). Every AI call is logged in `ai_calls` with tokens and cost, cached by a hash of the input (same input never costs twice), and stopped by the hotel's daily AI limit (research E §8; DM-P1).

**Test names** below are the plan for the qa-engineer and backend-engineer. Each must-never rule gets at least one test that fails if the rule is broken.

### #1 Room Assignment — code

- **Input:** the ordered room list from #2; staff on shift; load (room credits by room type and cleaning type — needs PI-15); floors; per-person limits.
- **Runs when:** start of shift, checkout, absence, `inspection_failed`, supervisor request (plan §5).
- **Output:** list of room → employee, each with a reason. Rework goes to the **same cleaner**; the supervisor may reassign (**PI-21, accepted D-007**). Writes `assignments`.
- **Events:** `task_assigned`.
- **Must never:** go over the per-person limit; assign someone who is absent; move a room that is being cleaned without supervisor OK.
- **Tests:** `test_assignment_never_exceeds_limit`, `test_assignment_skips_absent_staff`, `test_assignment_does_not_move_room_in_cleaning_without_ok`, `test_rework_goes_to_same_cleaner`.
- **Cost:** ₹0.

### #2 Cleaning Priority — code (optional LLM for guest notes)

- **Input:** room states; departures; arrivals and times; early check-in; VIP; late checkout; DND / make-up-room flags; stayovers; rush requests (`rush_requested`, PI-06).
- **Output:** ordered list with a reason per room. Rooms with missing data are **flagged**, not hidden.
- **Events:** none (the result goes to #1 through the Orchestrator).
- **Must never:** hide a room because data is missing; schedule a DND or refused-service room.
- **Tests:** `test_priority_flags_room_with_missing_data`, `test_priority_never_schedules_dnd_or_refused`.
- **Cost:** ₹0 for the code. The optional LLM for guest notes depends on X2. The LLM may only read notes; the order is made by code.

### #3 Room Inspection — vision + code

- **Input:** checklist results, notes, photos, the hotel's inspection rules.
- **Code first:** before the AI runs, code checks every must-do item is ticked and the required photos exist. If not → Fail or Needs review without calling the AI.
- **Output:** Pass / Fail / Needs review + issues (item, photo, confidence). Writes `inspections`, `inspection_issues`.
- **Events:** `inspection_passed`, `inspection_failed`, `inspection_needs_review` (docs/EVENTS.md).
- **Must never:** give a final Pass where the hotel requires a person; pass with a must-do item unticked.
- **Tests:** `test_inspection_unticked_must_do_never_passes` (AI mocked to say "pass"), `test_inspection_human_required_never_final_pass`, `test_inspection_low_score_needs_review`, `test_inspection_person_in_photo_needs_review`.
- **Cost:** depends on X2 (one vision call per inspection, photos shrunk to about 1000 px first — research E §8).

### #4 Room Readiness — code only

- **Input:** task, inspection, open repairs, flags, the active rule set (R1–R6, docs/ROOM_STATES.md §5).
- **How:** locks the room row (`SELECT … FOR UPDATE`) and checks the `rooms.version`, so two runs cannot both mark it.
- **Output:** Ready / Not ready + the list of failed rules.
- **Events:** `room_ready` (only this agent may produce it), `room_not_ready`.
- **Must never:** mark Ready with any check missing.
- **Tests:** one test per rule — `test_ready_blocked_when_R1_fails` … `test_ready_blocked_when_R6_fails`; `test_only_agent_4_can_set_ready` (any other code path that sets Ready fails); `test_ready_twice_same_event_once`.
- **Cost:** ₹0.

### #5 Damage Reporting and Triage — vision + LLM

- **Input:** report text, voice-note text (audio deleted after it becomes text), photos, room. Started by `damage_reported`.
- **Output:** damage record (category, place, severity, confidence) in `damage_reports`; optional guest-charge **draft** in `guest_charge_drafts` waiting for approval.
- **Events:** `repair_requested`.
- **Must never:** claim damage from an unclear photo (→ Needs review); create or post a guest charge itself (it only makes a draft; posting needs a manager approval).
- **Tests:** `test_damage_unclear_photo_needs_review`, `test_damage_never_posts_charge`, `test_charge_draft_needs_approval`.
- **Cost:** depends on X2 (vision + LLM). Speech-to-text provider: plan §10 decision 4 (PI-12, open).

### #6 Maintenance Coordination — code (optional LLM for unclear requests)

- **Input:** `repair_requested`; teams; skills (PI-16); availability.
- **Output:** repair task in `maintenance_requests`; a block request in `room_blocks` when needed.
- **Events:** `room_blocked`, `repair_done`.
- **Must never:** close a repair without evidence when the hotel requires it, unless a manager approved it (PI-08; two-person rule §4).
- **Tests:** `test_repair_close_needs_evidence_or_approval`, `test_repair_close_approver_not_requester`.
- **Cost:** ₹0 for the code; optional LLM depends on X2.

### #7 Linen Inventory — code

- **Owns all linen stock.**
- **Input:** counts, `linen_delivered`, usage, requests, occupancy forecast.
- **Output:** stock by item and location (sum of `stock_movements`), par alerts, forecast.
- **Events:** none (alerts are results shown on screens).
- **Must never:** change stock without a movement row.
- **Tests:** `test_linen_stock_changes_only_by_movement` (no UPDATE path on a stock number exists; stock equals the sum of movements).
- **Cost:** ₹0.

### #8 Cleaning Supplies — code

- **Input:** supply requests (`supply_requested`), usage, counts, par levels.
- **Output:** low-stock alerts; purchase **draft** in `purchase_drafts`.
- **Events:** none.
- **Must never:** order anything without a person's approval.
- **Tests:** `test_purchase_draft_never_orders_without_approval`, `test_supply_stock_changes_only_by_movement`.
- **Cost:** ₹0.

### #9 Laundry Management — code

- **Owns batches only** (`laundry_batches`), not stock. Stock moves go through #7's `stock_movements`.
- **Input:** batch sent, batch returned with a handover record.
- **Output:** batch status.
- **Events:** `linen_delivered` (only with a handover record).
- **Must never:** mark a batch delivered without a handover record (who, count, time). The database CHECK also blocks it.
- **Tests:** `test_laundry_delivered_needs_handover`.
- **Cost:** ₹0.

### #10 Staff Performance — code (optional LLM)

- **Input:** finished tasks, times, inspection results.
- **Output:** measures, each **with its formula shown**.
- **Events:** none.
- **Must never:** make job decisions; rank people without showing the formula; show individual data to anyone below supervisor. Safeguards (research I, P15): no GPS, formula shown, no automatic discipline.
- **Tests:** `test_performance_hidden_from_staff_and_front_desk`, `test_performance_shows_formula`.
- **Cost:** ₹0 for the code; optional LLM depends on X2.

### #11 Lost and Found — embeddings (pgvector) or LLM for matching + code (PI-13, open)

- **Input:** `item_found` (staff), `loss_reported` (front desk / manager).
- **Output:** record in `lost_items` / `guest_loss_reports`; matches in `item_matches` with reason and score (embeddings find candidates, code scores — **Proposal — to decide PI-13**); return request in `approvals`. Reminder at the end of the holding period.
- **Events:** none beyond its inputs (docs/EVENTS.md lists `item_found` and `loss_reported` as inputs from the API).
- **Must never:** return an item without an ID check and an approval. Logs "ID checked by X". **Never stores an ID image.**
- **Tests:** `test_return_needs_id_check_and_approval`, `test_no_id_image_column_or_upload`.
- **Cost:** depends on X2 (one embedding per record; vector size 512 or 768, PI-13).

### #12 Housekeeping Analytics — code (SQL), optional LLM text

- **Input:** a report request or a schedule.
- **Output:** numbers made by SQL. Any AI text is labelled **"AI summary"** and may only describe numbers that SQL produced.
- **Events:** none.
- **Must never:** invent numbers.
- **Tests:** `test_ai_summary_numbers_all_come_from_sql` (every number in the summary appears in the SQL result), `test_ai_summary_label_shown`.
- **Cost:** ₹0 for SQL; optional LLM depends on X2.

---

## 7. Who starts what (Orchestrator routing)

From docs/EVENTS.md ("What the Orchestrator does next"). Shown here so each agent's trigger is in one place. Rows marked with a PI or DM ID are **Proposal — to decide**.

| Event | Orchestrator starts |
|---|---|
| `pms.checkout`, `pms.arrival_expected`, `pms.late_checkout`, `rush_requested`, shift start, absence | #2 then #1 (`pms.checkout` first sets room → Dirty, PI-02) |
| `task_assigned` | no agent — board and phone update |
| `cleaning_started`, `cleaning_paused` | no agent — board update |
| `inspection_failed` | rework: same task back to the same cleaner (PI-21), then #1 |
| `cleaning_done` | room → Clean (PI-18); #3 (or #4 if inspection is skipped by a hotel rule) |
| `inspection_passed` | room → Inspected only from Clean (PI-18, ISS-037); #4 |
| `inspection_needs_review` | no agent — ask the supervisor |
| `damage_reported` | #5 |
| `repair_requested` | #6. **POC (D-026):** #4 only, so R4 takes Ready away |
| `repair_done` | room → Dirty (PI-02), new task, #2 then #1. **POC (D-026):** not routed yet; Ready comes back only at the next Finish or Pass |
| `linen_delivered` | #7 |
| `supply_requested` | #8 |
| `item_found`, `loss_reported` | #11 |
| `room_blocked` | room → Out of order or Out of service (PI-22) |
| `room_not_ready` | no agent — show failed rules on the board |
| `room_ready`, and the condition changes listed in §5.4 | PMS write-back (§5.4; which ones: PI-18, D-007); `room_ready` also updates all screens |
| `pms_writeback_failed` | no agent — show to the supervisor (stored: DM-P10) |
| schedule / request | #10, #12 |

---

## 8. Open points in this file

| ID | What | Status |
|---|---|---|
| AC-P1 | `hop_count` limit number | Proposal — to decide |
| AC-P2 | retry wait times and max tries for jobs | Proposal — to decide |
| AC-P3 | default AI score threshold | Proposal — to decide |
| AC-P4 | catch-up poll interval | Proposal — to decide |
| AC-P5 | webhook timestamp tolerance (research D suggests 5 minutes) | Proposal — to decide |
| PI-02, PI-04, PI-07, PI-08, PI-11, PI-12, PI-13, PI-15, PI-16 | see docs/PLAN_ISSUES.md | Proposal — to decide |
| DM-P1, DM-P5, DM-P6, DM-P10 | AI limit column, pms_events, processed_events, failed write-backs (docs/DATA_MODEL.md) | Proposal — to decide |
| X1 | Redis or Postgres queue — contracts here work with either | Decided: Postgres jobs table (D-023) |
| X2 | AI provider — sets the cost of AI agents | Owner decides |
| P7 | Apaleo as first real PMS test system | Proposal — to decide |
