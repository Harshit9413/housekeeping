# Data Model

Date: 2026-12-07. Written in easy words. Owner of this file: architect.

**Sources:** MASTER_PROMPT §9 (the 33 table names), docs/PROJECT_PLAN.md §3–§8, docs/DECISIONS.md (D-006), docs/PLAN_ISSUES.md, research C (agent design), D (backend), E (AI), I (security), docs/ROOM_STATES.md, docs/EVENTS.md.

Words used: *table* = one list of records in the database. *Column* = one field in that list. *FK* (foreign key) = a column that points to a row in another table. *ERD* = a diagram of tables and their links. *RLS* (row-level security) = the database itself hides rows that belong to another hotel.

**How to read this file**
- Table names come from MASTER_PROMPT §9 and are used exactly.
- Column lists are a **first draft** for Phase 1. The column *ideas* come from the sources named. Exact column names may change when the database-engineer writes the migrations.
- Anything not decided is marked **Proposal — to decide** with an ID. IDs starting with `DM-` are new proposals made in this file.

---

## 1. Rules for every table

1. **`hotel_id` on every table except `hotels`.** (MASTER_PROMPT §9; database-engineer file.) There are no global lookup tables. `roles` also has `hotel_id`: each hotel gets its own copy of the 6 roles.
2. **Audit columns on every table:** `created_at`, `created_by`, `updated_at`, `updated_by`.
   - `created_by` / `updated_by` hold a user ID **or** an agent name (for example `agent:#4`) **or** `system`. Plan §1 rule 4: who or what did it.
   - Times are stored in UTC (docs/ARCHITECTURE.md §6).
3. **Append-only tables** (rows are never changed or deleted; a fix is a new row): `room_status_history`, `stock_movements`, `events_outbox` (except its sending fields: `sent_at`, `attempts`, `status`, `last_error`), `agent_runs`, `ai_calls`, `audit_log`. On these, `updated_at`/`updated_by` equal the created values.
4. **IDs** are UUIDs (random unique labels). Needed for random photo file names (research I) and safe to show in URLs.
5. **Status values are fixed lists** (CHECK or enum), so unknown values cannot be stored. Room values must match docs/ROOM_STATES.md (database-engineer file).
6. **No guest names.** Guests are referenced only by the PMS reservation ID (`pms_reservation_ref`). (research I.)
7. **Photos are files.** The database keeps only the file path. Never store an ID image anywhere. (plan §8; research I.)
8. **Stock changes only through `stock_movements` rows.** No code updates a stock number directly. (plan §5 #7 "must never change stock without a movement".)

---

## 2. ERD — the 33 tables

Every table (except `hotels`) also links to `hotels` through `hotel_id`. Those 32 lines are **not drawn**, to keep the picture readable.

```mermaid
erDiagram
    hotels ||--o{ rooms : has
    hotels ||--o{ readiness_rule_sets : has
    hotels ||--o{ roles : has
    roles ||--o{ users : gives
    users ||--o| staff : "is (optional)"
    rooms ||--o{ room_status_history : logs
    rooms ||--o{ tasks : gets
    staff ||--o{ shifts : works
    shifts ||--o{ assignments : holds
    staff ||--o{ assignments : gets
    tasks ||--o{ assignments : "assigned by"
    tasks ||--o| checklists : uses
    checklists ||--o{ checklist_items : contains
    tasks ||--o{ photos : has
    checklist_items ||--o{ photos : proves
    tasks ||--o{ inspections : checked_by
    inspections ||--o{ inspection_issues : finds
    inspection_issues }o--o| photos : shows
    rooms ||--o{ damage_reports : has
    damage_reports ||--o{ photos : has
    damage_reports ||--o| guest_charge_drafts : may_make
    damage_reports ||--o| maintenance_requests : may_make
    rooms ||--o{ maintenance_requests : has
    maintenance_requests ||--o{ photos : evidence
    maintenance_requests ||--o{ room_blocks : may_block
    rooms ||--o{ room_blocks : blocked_by
    linen_items ||--o{ stock_movements : moves
    supply_items ||--o{ stock_movements : moves
    laundry_batches ||--o{ stock_movements : moves
    supply_items ||--o{ supply_requests : asked_for
    supply_items ||--o{ purchase_drafts : ordered_by
    lost_items ||--o{ item_matches : matched
    guest_loss_reports ||--o{ item_matches : matched
    lost_items ||--o{ photos : has
    approvals |o--o| guest_charge_drafts : decides
    approvals |o--o| purchase_drafts : decides
    approvals |o--o| lost_items : "decides return"
    approvals |o--o| inspections : "reviews override"
    approvals |o--o| maintenance_requests : "close without proof"
    agent_runs ||--o{ ai_calls : makes
    events_outbox ||--o{ agent_runs : starts
    users ||--o{ audit_log : acts
```

---

## 3. The 33 tables (short column lists)

Every table also has `id`, `hotel_id` (except `hotels`) and the 4 audit columns. They are not repeated below.

### 3.1 Hotel, people, login

| Table | Main columns | Source / notes |
|---|---|---|
| **hotels** | name, time_zone, pms_kind, pms_writeback_as (`clean` / `inspected`), inspection_mode, photo_keep_days (default 90), lost_item_hold_days, settings (JSON) | plan §4 ("Clean or Inspected — hotel setting"), plan §8, research I (90 days). `ai_daily_limit` → **Proposal — to decide DM-P1** (E §8, M4). |
| **users** | role_id, display_name, email (web only), password_hash (web only), pin_hash (phones only), failed_pin_count, locked_until, last_login_at, is_active | plan §8 login; research I (Argon2id — **Proposal — to decide**; plan §8 says only "hashed passwords"; PIN lock). See docs/PERMISSIONS.md §4. |
| **roles** | name (`manager`, `supervisor`, `front_desk`, `staff`, `maintenance`, `admin`), description | plan §3. |
| **staff** | user_id, display_name, staff_kind (`cleaner`, `maintenance`, `supervisor`, `front_desk`, `manager`), max_credits_per_shift, home_floor, is_active | plan §5 #1 ("limits", "floors"). `skills` list → **Proposal — to decide PI-16**. |
| **shifts** | staff_id, shift_date, starts_at, ends_at, status (`planned`, `present`, `absent`) | plan §5 #1 ("staff on shift", "absence"). |

### 3.2 Rooms and readiness

| Table | Main columns | Source / notes |
|---|---|---|
| **rooms** | number, floor, room_type (text until PI-15), pms_room_ref, occupancy, condition, board_state, dnd, refused_service, make_up_room, late_checkout, early_arrival, vip, version | plan §4 (4 separate facts). Values: docs/ROOM_STATES.md §1–§2. `version` goes up on every change (research C: `rooms.version` check). **P2-T08 (simple POC, 0007_room_states.py) built** occupancy, condition and the 6 flags; `board_state` waits for P2-T10..T13 (PI-01). |
| **room_status_history** | room_id, from_condition, to_condition, from_occupancy, to_occupancy, board_state, changed_by_type (`user` / `agent` / `orchestrator` / `pms`), changed_by, reason, event_id | plan §1 rule 4; PI-02. Append-only. **Built in P2-T08** (db/rooms.py `change_room()` writes the room and one history row in one step), without `board_state`. A flag change is named in `reason`, e.g. `DND on [dnd=True]` (no flag columns). |
| **readiness_rule_sets** | version, rules (JSON: which of R1–R6 are on, photos needed, inspection required or skip rule; only R1–R6 true/false built), is_active, effective_from | plan §4 R1–R6; docs/ROOM_STATES.md §5. A new rule set is a new row (old versions kept for tracing). **Built in P2-T09 (simple POC, owner-approved):** no is_active or effective_from; the newest version is active. Add-only (the app can read and add, never change or delete). Only R2 and R3 can be off; the database refuses anything else. |

### 3.3 Work: tasks, checklists, photos, inspections

| Table | Main columns | Source / notes |
|---|---|---|
| **tasks** | room_id, task_date, cleaning_type (`departure`, `stayover`, `pickup`, `deep_clean`), status, priority_rank, priority_reason, credits, started_at, done_at, rework_of_task_id, client_action_id | plan §4, §5 #1–#2. **One open task per room per day** with a partial unique index (research C, own recommendation — **Proposal — to decide DM-P2**). **P2-T10 (simple POC, 0009_tasks_and_guards.py) built** a small `tasks` table: room_id, status (`pending`, `assigned`, `ready`, `not_ready`), priority, priority_reason, staff_id, assign_reason; only agent #4 may set `ready` (database trigger). **Migration 0010** adds the one-task rule as **one open task per room** (not per day: the POC table has no task_date), `uq_tasks_one_open_per_room ON tasks (hotel_id, room_id) WHERE status <> 'ready'`; built on the owner's "fix 2 and 3" (2026-12-10). |
| **assignments** | task_id, staff_id, shift_id, reason, assigned_by_type (`agent` / `user`), assigned_by, is_current, replaced_at | plan §5 #1 ("with a reason"). A reassignment adds a new row and sets the old one `is_current = false`, so history is kept. |
| **checklists** | task_id (empty = template), template_id, cleaning_type, name | plan §4 R1. Template rows and per-task copies in one table → **Proposal — to decide DM-P3**. |
| **checklist_items** | checklist_id, label, section (`normal` / `restock`), is_must_do, needs_photo, is_ticked, ticked_by, ticked_at, client_action_id | plan §4 R1, R2, R6; PI-17 (restock = a checklist section — Proposal). |
| **photos** | file_path, sha256, task_id, checklist_item_id, inspection_id, damage_report_id, maintenance_request_id, lost_item_id, taken_at, delete_after | **Path only, no image bytes.** At least one link column is set (CHECK). File name is a random UUID; file is outside the web root; EXIF removed by re-saving (research I). No person flag column: a photo that shows a person is deleted, not stored (PI-11, Proposal). **Never an ID image** (plan §8). |
| **inspections** | task_id, result (`pass` / `fail` / `needs_review`), source (`ai`, `human`, `override`), inspector_user_id, confidence, needs_review_reasons, override_reason, approval_id, ai_call_id | plan §5 #3; X6 (Needs review = low score **or** code rule). |
| **inspection_issues** | inspection_id, checklist_item_id, photo_id, description, confidence | plan §5 #3 ("issues: item, photo, confidence"). |

### 3.4 Damage, charges, maintenance, blocks

| Table | Main columns | Source / notes |
|---|---|---|
| **damage_reports** | room_id, reported_by, note_text, voice_text, category, place, severity, confidence, status, needs_review_reasons, ai_call_id | plan §5 #5. Voice audio is deleted after it is turned into text (research I). |
| **guest_charge_drafts** | damage_report_id, pms_reservation_ref, amount, currency, reason, status (`draft`, `approved`, `rejected`), approval_id | plan §5 #5 ("never creates or posts a charge itself"). No guest names. |
| **maintenance_requests** | room_id, damage_report_id, team (text until PI-16), assigned_staff_id, priority, status, blocks_room, evidence_required, evidence_photo_id, close_without_evidence_approval_id, done_at | plan §5 #6. CHECK: status `done` needs `evidence_photo_id` **or** an approval when `evidence_required` is true. |
| **room_blocks** | room_id, maintenance_request_id, kind (`out_of_order`, `out_of_service`), reason, starts_at, expected_end, released_at, requested_by | plan §5 #6; B-Q3 (expected end time). |

### 3.5 Linen, supplies, laundry

| Table | Main columns | Source / notes |
|---|---|---|
| **linen_items** | name, unit, par_level | plan §5 #7 ("par alerts"). **No stock column.** |
| **supply_items** | name, unit, par_level, reorder_qty | plan §5 #8. **No stock column.** |
| **stock_movements** | item_kind (`linen` / `supply`), linen_item_id, supply_item_id, location, qty_change (+ or −), reason (`count`, `usage`, `issue`, `delivery`, `laundry_out`, `laundry_in`, `adjust`), laundry_batch_id, task_id, event_id | plan §5 #7. Append-only. **Stock = sum of movements** (a database view `stock_levels`, grouped by item and location — **Proposal — to decide DM-P4**). A correction is a new `adjust` row. |
| **supply_requests** | supply_item_id, qty, room_id, requested_by, status | plan §3 Staff ("supply reports"); `supply_requested` in docs/EVENTS.md. |
| **purchase_drafts** | supply_item_id, qty, reason, status (`draft`, `approved`, `rejected`), approval_id | plan §5 #8 ("never orders without human approval"). |
| **laundry_batches** | status (`sent`, `at_laundry`, `delivered`), sent_at, sent_counts (JSON), handed_over_by, received_by, delivered_counts (JSON), delivered_at | plan §5 #9. CHECK: status `delivered` needs handed_over_by, received_by, delivered_counts and delivered_at (the "handover record": who, count, time). |

### 3.6 Lost and found

| Table | Main columns | Source / notes |
|---|---|---|
| **lost_items** | room_id, found_by, found_at, description, category, storage_place, embedding `vector(N)`, status (`held`, `matched`, `returned`, `disposed`), hold_until, id_checked_by, id_checked_at, return_approval_id, returned_at | plan §5 #11. Logs "ID checked by X" (`id_checked_by`). **No column for an ID image, ever.** Reminder at `hold_until`. |
| **guest_loss_reports** | pms_reservation_ref, description, reported_at, embedding `vector(N)`, status | plan §5 #11. No guest names (research I). |
| **item_matches** | lost_item_id, guest_loss_report_id, score, reason, status (`suggested`, `confirmed`, `rejected`), confirmed_by | plan §5 #11 ("matches with reason and score"). |

### 3.7 Approvals, events, tracing

| Table | Main columns | Source / notes |
|---|---|---|
| **approvals** | kind (`guest_charge`, `lost_item_return`, `purchase_order`, `inspection_override`, `repair_close_without_evidence`), target_table, target_id, requested_by, reason, decision (`pending`, `approved`, `rejected`), decided_by, decided_at, decision_note | plan §1 rule 2, §7.1. **CHECK `decided_by <> requested_by`** (two-person rule, D-006 / summary §1 item 6). |
| **events_outbox** | event_id, event_name, payload (JSON, masked), idempotency_key, causation_id, correlation_id, hop_count, sent_at, attempts, status (`pending`, `sent`, `failed`), last_error | docs/EVENTS.md §1; research C (outbox written in the same database step; `causation_id` + `hop_count` limit). UNIQUE(hotel_id, idempotency_key). `status` + `last_error`: where a failed PMS write-back (`pms_writeback_failed`) is kept for the supervisor's "failed" list (research B §5) — **Proposal — to decide DM-P10**. **Built in P2-T04 as a simple POC (D-022):** only event_name, payload, idempotency_key, status; the other columns are not built. |
| **agent_runs** | agent_name, input_event_id, input_hash, status (`ok`, `needs_review`, `error`), output (JSON, masked), error_code, error_reason, model, tokens, cost, started_at, finished_at | plan §5 shared rules; X7. UNIQUE(hotel_id, agent_name, input_event_id) so the same event cannot run twice. **Built in P2-T07 as a simple POC:** agent_name, input_event_id, status, output, error_reason, started_at, finished_at; input_hash, error_code, model, tokens, cost are not built yet. The app login may only read and add rows (no change, no delete). |
| **ai_calls** | agent_run_id, provider, model, prompt_version, input_hash, tokens_in, tokens_out, seconds, cost, result_status, cache_hit | research E §8; X7. No raw guest data or photos stored here. |
| **audit_log** | actor_type (`user`, `agent`, `system`), actor_id, action, table_name, row_id, before (JSON, masked), after (JSON, masked), reason, at | plan §1 rule 4. Also logs PIN lockouts and PIN resets (research I). |

---

## 4. Proposed extra tables (not in MASTER_PROMPT §9)

All are **Proposal — to decide**. None is built until the owner says yes.

```mermaid
erDiagram
    room_types ||--o{ rooms : "type of"
    maintenance_teams ||--o{ maintenance_requests : handles
    maintenance_teams ||--o{ staff : "member (via skills)"
    pms_events ||--o{ events_outbox : "turned into"
    processed_events }o--|| events_outbox : "remembers"
```

| Table | ID | Main columns | Why / source |
|---|---|---|---|
| **room_types** | PI-15 | name, credits_departure, credits_stayover, credits_pickup, credits_deep_clean, minutes_departure, minutes_stayover, minutes_pickup, minutes_deep_clean, square_feet (optional) | plan §5 #1 needs "room credits by room type" but no table holds them. Square feet: research I. Then `rooms.room_type_id` replaces the text column. |
| **maintenance_teams** | PI-16 | name, skills (list) | plan §5 #6 needs "teams, skills". |
| **staff skills** | PI-16 | a simple list column `staff.skills` (not a separate table) | PI-16 says "simple list". |
| **pms_events** | DM-P5 (own recommendation, research C/D) | pms_source, external_event_id, received_at, signature_ok, payload (masked), processed_at. **UNIQUE(hotel_id, pms_source, external_event_id)**; insert with `ON CONFLICT DO NOTHING` | Stores every inbound PMS message once. Duplicates are skipped. See docs/AGENT_CONTRACTS.md §5. |
| **processed_events** | DM-P6 (own recommendation, research C) | consumer_name, event_id. **Primary key (consumer_name, event_id)** | Each consumer remembers which events it already handled, so the same event twice does no double work. |
| **jobs** | DM-P7 (research C; only if X1 = Postgres queue) | kind, payload, status (`pending`, `running`, `done`, `dead`), attempts, max_attempts, next_run_at, last_error, locked_until | Retry list for slow work (AI calls, PMS write-back). **Built in P2-T05 as a simple POC (D-023, X1 = Postgres):** only kind, payload, status (`pending`, `done`, `failed`); no running/dead, attempts, timers or last_error. |

Note: `pms_events`, `processed_events` and `jobs` still get `hotel_id` and the 4 audit columns.

---

## 5. pgvector for Lost and Found

- **pgvector** (a Postgres add-on that stores lists of numbers and finds similar ones) holds the `embedding` column on `lost_items` and `guest_loss_reports`. Source: research D (pgvector 0.8.7), research E §5.
- **Size: `vector(512)` or `vector(768)` — Proposal — to decide (PI-13).** Research E's own recommendation is Qwen3-Embedding-0.6B cut to 512 or 768 numbers. The model choice depends on X2 (AI provider, open). A local model is on hold by D-005.
- How it is used (PI-13, Proposal): embeddings only find *candidates*. Plain code then scores them (same category, close dates, same room). The score and reason go to `item_matches`.
- Index: HNSW with cosine distance — **Proposal — to decide DM-P8** (only needed if rows grow; 2 demo hotels may not need it).
- Embeddings are made from the **text description** only. Never from photos of people or ID documents.

---

## 6. Hotel walls: RLS through a non-owner app role

Source: research D, research I; summary §1 item 7 (accepted direction, D-006); docs/ARCHITECTURE.md §4.

1. **Two database roles** (database logins):
   - `hk_owner` — owns the tables, runs migrations only.
   - `hk_app` — what the app uses. **Not owner, not superuser, no BYPASSRLS.** RLS does not apply to the table owner, so the app must never log in as `hk_owner`.
2. On every hotel table: `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY`.
3. One policy per table:
   `USING (hotel_id = current_setting('app.hotel_id')::uuid) WITH CHECK (hotel_id = current_setting('app.hotel_id')::uuid)`.
   For `hotels`: the same rule on `id`.
4. The app runs `SET LOCAL app.hotel_id = '<uuid>'` at the start of every transaction. **Background jobs and agents must set it too.**
5. The app also checks the hotel in code (second wall). Both stay.
6. Test: with the seed's 2 hotels, asking for a row of hotel B while logged in to hotel A gives **404/403**, and a raw SQL query as `hk_app` returns 0 rows of hotel B.

As built in P1-T06 (migration 0002, choices in D-011):
- `hk_owner` is, for now, the database admin login from .env (`POSTGRES_USER`). `hk_app` is made by migration 0002; its password comes from `HK_APP_PASSWORD`.
- The policy is named `hotel_wall` and uses `nullif(current_setting('app.hotel_id', true), '')::uuid`, so "no hotel set" gives 0 rows and no error.
- The app sets the hotel with `set_config('app.hotel_id', …, true)` (the same as `SET LOCAL`, but it takes a parameter): `db.hotel_tx()` / `db.set_hotel()`.
- Login runs before the hotel is known. Two small owner-run functions, `hotel_of_user(id)` and `hotel_of_email(email)`, give back only the hotel id of an active user.
- `hk_app` rights: `audit_log` read + add only (rule 3 in §2); `hotels` read + change only; `rooms` read + add + change only (no delete: rooms are kept for history, D-016); other tables read, add, change, delete.

Open: how Admin works across hotels (one admin per hotel, or a cross-hotel admin) — **Proposal — to decide DM-P9**. For the POC, one admin user per hotel.

---

## 7. Seed data (fake only)

All names, emails and PINs are made up. No real guest or staff data. (MASTER_PROMPT; database-engineer file.)

- **2 hotels** (X3 accepted, D-006 — this wins over "1 hotel" in MASTER_PROMPT §10): "Demo Hotel A" and "Demo Hotel B".
- **Demo Hotel A: 50 rooms on 3 floors: 17 + 17 + 16** (PI-14 accepted, D-016):
  - Floor 1: 101–117
  - Floor 2: 201–217
  - Floor 3: 301–316
- **Demo Hotel A staff (13):** 8 cleaners, 2 maintenance, 1 supervisor, 1 front desk, 1 manager. Plus 1 admin user (DM-P9).
- **Demo Hotel B (small, D-016):** 5 rooms (101–105) on floor 1; 1 cleaner, 1 maintenance, 1 supervisor, 1 front desk, 1 manager, 1 admin.
- Fake names like "Cleaner A1" … "Cleaner A8". Fake emails end in `@example.test` (a domain kept for tests).
- Test PINs and passwords are made by the seed script and printed once in the terminal. They are never committed. Only Argon2id hashes are stored.
- The seed runs once: a second run changes nothing and says so (D-016).
- As built in P1-T07: `db/seed.py` (`make seed`) adds hotels, rooms, roles, users, staff and one audit row per hotel. The `rooms` table is small for now (migration 0003: number, floor, room_type, pms_room_ref, version; `hk_app` cannot delete rooms). The last two lines wait for their tables (later phases).
- 1 `readiness_rule_sets` row per hotel: version 1, R1–R6 all on (built in P2-T09).
- A few linen and supply items with par levels, and one opening `count` row in `stock_movements` each (so stock starts from a movement too).
- Room types for credits only if PI-15 is accepted.

---

## 8. Open points in this file

| ID | What | Status |
|---|---|---|
| PI-14 | 17/17/16 rooms per floor | accepted (D-016) |
| PI-15 | room_types table | Proposal — to decide |
| PI-16 | maintenance_teams + staff skills | Proposal — to decide |
| PI-13 | vector size 512 or 768; embeddings first | Proposal — to decide |
| DM-P1 | `hotels.ai_daily_limit` (per-hotel AI limit, E §8, M4) | Proposal — to decide |
| DM-P2 | one open task per room per day (partial unique index) | Built in the simple POC as one open task per room (migration 0010, owner: "fix 2 and 3", 2026-12-10); "per day" left out (no task_date); owner confirmed "per room is fine" (2026-12-10) |
| DM-P3 | templates and per-task checklists in one table | Proposal — to decide |
| DM-P4 | `stock_levels` view = sum of movements | Proposal — to decide |
| DM-P5 | pms_events table | Proposal — to decide |
| DM-P6 | processed_events table | Proposal — to decide |
| DM-P7 | jobs table (depends on X1) | Decided — D-023 (simple POC built in P2-T05) |
| DM-P8 | HNSW index for vectors | Proposal — to decide |
| DM-P9 | admin per hotel vs cross-hotel admin | Proposal — to decide |
| DM-P10 | `events_outbox.status` + `last_error` hold failed PMS write-backs (`pms_writeback_failed`) | Proposal — to decide |
| PI-11 | photos with a person are deleted, not stored (no flag column) | Proposal — to decide |
| X1, X2 | queue and AI provider | X1 decided: Postgres jobs table (D-023). X2: owner decides |
