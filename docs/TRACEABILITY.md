# Traceability — every plan line → design → flow → screen → task → code → test

This file ties each line of [docs/PROJECT_PLAN.md](PROJECT_PLAN.md) to the place that answers it. If a line changes, you can see at once what else must change.

## How to use this file

- **Plan line** = the line number in docs/PROJECT_PLAN.md (v2). The plan is never edited, so the numbers stay true.
- **Design** = the section in a design doc that turns the line into a design. Short names: ARCH = [ARCHITECTURE](ARCHITECTURE.md), RS = [ROOM_STATES](ROOM_STATES.md), EV = [EVENTS](EVENTS.md), DM = [DATA_MODEL](DATA_MODEL.md), AC = [AGENT_CONTRACTS](AGENT_CONTRACTS.md), PERM = [PERMISSIONS](PERMISSIONS.md), API = [API_SPEC](API_SPEC.md), UI = [UI_SPEC](UI_SPEC.md), TP = [TEST_PLAN](TEST_PLAN.md), TS = [TECH_STACK](TECH_STACK.md).
- **Flow** = a story in [FLOWS.md](FLOWS.md) (F1–F13).
- **Screens** = screen IDs from UI_SPEC (M = Manager, S = Supervisor, F = Front Desk, E = Employee, T = Maintenance, A = Admin, X = other web screens in UI §8). A and X screens are all **Proposal — to decide (UI-P5)**.
- **Tasks** = task IDs from [PHASES.md](PHASES.md); the sub-phase is in brackets.
- **Planned code** = where the code will live. **Planned — not written.** The top folders exist since P1-T01 (TR-P1, see ARCH §8); sub-folders are still planned. When code exists, replace the planned path with the real file.
- **Test** = the test that proves the line (names from TEST_PLAN). A `.spec.ts` file is a Playwright browser test in tests/e2e/.
- A plan line with no test is a gap. Write it in docs/ISSUES.md.

Planned code folders (TR-P1): `api/routers/<group>.py`, `worker/orchestrator/`, `worker/agents/a01_assignment` … `a12_analytics`, `worker/pms/adapters/`, `worker/pms/mock/`, `worker/ai_gateway/`, `db/migrations/`, `web/src/screens/<ID>`, `tests/`, `tests/e2e/`.

## §0 What changed in v2

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 6 | Two-way PMS link; "ready" goes back to the PMS | AC §5, EV §2 + §5, RS §6, API §4–5; which changes are written back: PI-18 (D-007) | F1, F11 | — | removed with 2.1 (D-020) | worker/pms/adapters/, worker/pms/mock/ | test_writeback_only_from_status_event; checkout-to-ready.spec.ts |
| 7 | Front Desk view (read-only) — Proposal; plan §10 decision 2 is open | UI §5, PERM §2; PI-06 (open) | F8 | F-01–F-03 | P3-T12 (3.5) | web/src/screens/F-01…F-03 | front-desk.spec.ts; test_front_desk_cannot_change_status |
| 8 | Room states and per-hotel readiness rules | RS §1–5 | F1 | A-04 (Proposal, UI-P5) | P2-T08, P2-T09 (2.3) | worker/agents/a04_readiness/, db/migrations/; P2-T08: db/rooms.py, 0007_room_states.py | test_ready_blocked_when_R1_fails … R6; tests/test_room_states.py (P2-T08) |
| 9 | Agents never call each other; Orchestrator routes events | ARCH §1, AC §1 + §7, EV §1 | F1 | — | P2-T10 (2.4) | worker/orchestrator/ | test_agents_only_via_orchestrator_and_gateway |
| 10 | Safety rules rewritten | see §1 lines 26–29 | — | — | — | — | — |
| 11 | Guest-charge, voice-note, offline-clash, lost-item ID flows | AC #5, RS §7, AC #11, PERM §3 | F3, F7, F6 | E-04, M-10 | P4-T03, P4-T04 (4.3); P3-T08 (3.3); P6-T03 (6.2) | worker/agents/a05_damage/, web/src/ (offline queue), worker/agents/a11_lost_found/ | test_<type>_needs_human_approval (type = guest charge); offline-clash.spec.ts; test_no_id_image_column_or_upload |
| 12 | Linen vs Laundry: one owner of stock | AC #7 + #9, DM §3.5 | F4 | X-02, X-03 | P5-T02–T04 (5.2) | worker/agents/a07_linen/, worker/agents/a09_laundry/ | test_linen_stock_changes_only_by_movement; ownership rule test (P5-T04, no name yet — TR-P2) |
| 13 | New sections: privacy, scope, measures, open decisions | see §8, §9, §10 below | — | — | — | — | — |

## §1 The product in simple words

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 16 | Smart control room for housekeeping | ARCH §1–3 | F1 | all | all phases | all | checkout-to-ready.spec.ts (TP §12) |
| 19 | Manager (web) sees rooms, problems, workload, stock, reports, approvals | UI §3, PERM §1–2 | F12 | M-01–M-11 | P6-T05 (6.3) | web/src/screens/M-01…M-11 | manager-dashboard.spec.ts |
| 20 | Supervisor (web, tablet): assign, watch, review | UI §4, PERM §1–2 | F1, F2 | S-01–S-05 | P3-T09–T11 (3.4); P4-T07 (4.2) | web/src/screens/S-01…S-05 | supervisor-assign.spec.ts; live-board.spec.ts; inspection-review.spec.ts |
| 21 | Front Desk (web, read-only): status, ready time, rush — Proposal; plan §10 decision 2 is open | UI §5; PI-06 (open) | F8 | F-01–F-03 | P3-T12 (3.5) | web/src/screens/F-01…F-03 | front-desk.spec.ts |
| 22 | Staff (phone): next room, checklist, photos, requests | UI §6 | F1, F3, F5, F7 | E-01–E-06 | P3-T01–T07 (3.1, 3.2) | web/src/screens/E-01…E-06 | staff-my-rooms.spec.ts; staff-clean-room.spec.ts |
| 23 | Maintenance (phone): repairs, updates, photos | UI §7 | F3 | T-01–T-04 | P4-T06 (4.4) | web/src/screens/T-01…T-04 | maintenance.spec.ts |
| 26 | Safety rule 1: AI reads messy input only; never sets status, numbers, stock or decisions | ARCH §6, AC §1, AC §3 | F2, F3, F12 | — | P4-T01 (4.1); P6-T04 (6.3) | worker/ai_gateway/ | test_no_ai_route_sets_ready; test_ai_summary_numbers_all_come_from_sql |
| 27 | Safety rule 2: a person approves sensitive actions | AC §4, PERM §3, API §3.10; open: PI-07 (overrides), PI-08 (who approves a repair close); decided: PI-20 (two-person rule with 1 manager — D-007) | F2, F3, F5, F6 | M-10, S-03, T-05 (approver: PI-08 — open) | P4-T04 (4.3); P4-T07 (4.2); P4-T05, P4-T06 (4.4); P5-T08 (5.3); P6-T03 (6.2) | api/routers/approvals.py | test_<type>_needs_human_approval; test_repair_close_approver_not_requester (approver: PI-08 — open); approvals.spec.ts |
| 28 | Safety rule 3: ready only when every rule passes; only #4 | RS §5, AC #4; who sets Clean/Inspected: PI-02 (open), PI-18 (D-007) | F1 | A-04 (Proposal, UI-P5) | P2-T09, P2-T13 (2.3, 2.4) | worker/agents/a04_readiness/ | test_ready_blocked_when_R1_fails … R6; test_only_agent_4_can_set_ready |
| 29 | Safety rule 4: everything traceable | ARCH §5, DM §3.7 | all | — | P1-T08 (1.2); P2-T07 (2.2) | db/migrations/ (audit_log, room_status_history, agent_runs, ai_calls); P2-T07: db/agent_runs.py, 0006_agent_runs.py | test_every_status_change_has_audit_row; test_agent_run_logged_with_cost; P2-T07: tests/test_agent_runs.py |

## §2 Business problems it solves

| Plan line | Problem → answered by | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 32 | Hand-made lists, uneven work → #1, #10 | AC #1 + #10 | F1, F12 | S-01, S-04 | P2-T12 (2.4); P6-T01 (6.1) | worker/agents/a01_assignment/, a10_performance/ | supervisor-assign.spec.ts; supervisor-workload.spec.ts |
| 33 | No cleaning order → #2, rush | AC #2 | F1, F8 | F-03, E-01 | P2-T11 (2.4); P3-T12 (3.5) | worker/agents/a02_priority/ | front-desk.spec.ts |
| 34 | Stayover, DND, refused not tracked → §4, #2 | RS §1, AC #2; stayover end state: PI-03 (open) | F1 | E-05 | P2-T08 (2.3); P2-T11 (2.4); P3-T06 (3.1) | db/migrations/ (service flags; P2-T08: 0007_room_states.py), worker/agents/a02_priority/, web/src/screens/E-05 | staff-dnd.spec.ts; test_priority_never_schedules_dnd_or_refused |
| 35 | Front desk can't see progress → write-back, FD view, live | EV §5, UI §5, API §6 | F11, F8 | F-01 | P3-T09, P3-T12 (3.4, 3.5); write-back removed with 2.1 (D-020) | worker/pms/, api/routers/ (SSE) | live-board.spec.ts; live-reconnect.spec.ts; test_sse_only_own_hotel |
| 36 | Quality checks from memory → #3, checklists | AC #3, UI §6 | F2 | E-02, S-03, A-05 (Proposal, UI-P5) | P3-T02 (3.1); P4-T02 (4.2) | worker/agents/a03_inspection/ | inspection-review.spec.ts; 50-photo test (TP §7; needs the owner's explicit approval first, PI-23) |
| 37 | Damage told by mouth → #5, #6 | AC #5 + #6 | F3 | E-04, T-01–T-04 | P3-T05 (3.2); P4-T03, P4-T05 (4.3, 4.4) | worker/agents/a05_damage/, a06_maintenance/ | staff-damage.spec.ts; maintenance.spec.ts |
| 38 | Room marked ready too early → #4 | RS §5, AC #4 | F1 | — | P2-T13 (2.4) | worker/agents/a04_readiness/ | test_only_agent_4_can_set_ready |
| 39 | Linen and supplies run out → #7, #8, #9 | AC #7–#9 | F4, F5 | E-06, M-08 | P5-T02–T08 (5.2, 5.3) | worker/agents/a07_linen/, a08_supplies/, a09_laundry/ | stock-alerts.spec.ts; staff-supplies.spec.ts |
| 40 | Laundry status unknown → #9 | AC #9 | F4 | X-02 | P5-T03 (5.2) | worker/agents/a09_laundry/ | test_laundry_delivered_needs_handover; ownership rule test (P5-T04, no name yet — TR-P2) |
| 41 | Lost items handled loosely → #11 | AC #11; Front Desk scope: PI-19 (D-007) | F6 | E-07, X-01 | P6-T02, P6-T03 (6.2) | worker/agents/a11_lost_found/ | test_vector_search_only_own_hotel; approvals.spec.ts |
| 42 | No useful reports → #12 | AC #12 | F12 | M-09 | P6-T04 (6.3) | worker/agents/a12_analytics/ | analytics.spec.ts |
| 44 | Who benefits | ARCH §1 | — | — | — | — | covered by the rows above |
| 46 | Any country: languages, time zones, any PMS | UI §1.4, DM §3.1, AC §5 | — | A-01 (Proposal, UI-P5) | P7-T01, P7-T02 (7.1); PMS part removed with 2.1 (D-020) | web/src/i18n/, worker/pms/adapters/ | i18n.spec.ts |

## §3 Users, roles and login

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 49 | Manager: everything for their hotel | PERM §1–3 | F9 | M-* | P1-T05 (1.3) | api/routers/auth.py, api/ (permission check) | test_every_route_has_permission_check |
| 50 | Supervisor: no purchase or guest-charge approval | PERM §2–3 | F9 | S-* | P1-T05 (1.3) | same | test_every_route_has_permission_check |
| 51 | Front Desk: no status change, no staff performance | PERM §2; PI-06 (open), PI-19 (D-007) | F9 | F-* | P1-T05 (1.3) | same | test_front_desk_cannot_change_status |
| 52 | Staff: own data only | PERM §2 | F9 | E-* | P1-T05 (1.3) | same | test_every_route_has_permission_check |
| 53 | Maintenance: no cleaning status change | PERM §2 | F9 | T-* | P1-T05 (1.3) | same | test_every_route_has_permission_check |
| 54 | Admin: setup only | PERM §1, UI §8 | F9 | A-01–A-06 (Proposal, UI-P5) | P1-T05 (1.3) | web/src/screens/A-01…A-06 | seed.spec.ts |
| 56 | Login: email + password on web; PIN + name picker on phones | PERM §4, API §2 + §3.1, UI §2 | F9 | S-06 (PIN reset — not in plan line 56; PI-25, D-007) | P1-T05 (1.3) | api/routers/auth.py | seed.spec.ts (logs in as each role) |
| 57 | Every record has hotel_id; users see only their hotel | DM §6, PERM §5, API §2.3, ARCH §4 | F9 | — | P1-T06 (1.3) | db/migrations/ (RLS, role hk_app) | test_cross_hotel_id_returns_404; test_rls_raw_sql_hides_other_hotel; test_rls_no_hotel_set_returns_nothing; test_background_job_sets_hotel; cross-hotel.spec.ts |

## §4 Room states and readiness rules

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 61 | Occupancy from the PMS | RS §1.1 + §6.1 | F1 | F-01 | P2-T08 (2.3) | db/migrations/, worker/pms/adapters/; P2-T08: 0007_room_states.py, db/rooms.py | checkout-to-ready.spec.ts; tests/test_room_states.py |
| 62 | Condition: ours, sent back to the PMS | RS §1.2 + §3 + §6; PI-18 (who sets Clean/Inspected, what is written back — D-007), PI-22 (Out of service vs Out of order — D-007) | F1, F11 | F-01 | P2-T08 (2.3); write-back removed with 2.1 (D-020) | worker/pms/; P2-T08: 0007_room_states.py, db/rooms.py | test_writeback_only_from_status_event |
| 64 | Service flags (DND, refused, VIP …) | RS §1.3 + §6.2 | F1 | E-05 | P2-T08 (2.3); P3-T06 (3.1) | db/migrations/; P2-T08: 0007_room_states.py | staff-dnd.spec.ts; tests/test_room_states.py |
| 66 | Cleaning types, each with its checklist | RS §1.4 + §4, UI §6 | F1 | E-02, A-05 | P3-T02 (3.1) | web/src/screens/E-02 | staff-clean-room.spec.ts |
| 68 | Board: Pending → Assigned → Cleaning → Inspecting → Ready + side states | RS §2–3 | F1, F2 | S-02 | P3-T09 (3.4) | web/src/screens/S-02 | live-board.spec.ts |
| 70–76 | Readiness rules R1–R6, per hotel, versioned, code only | RS §5, AC #4 | F1 | A-04 (Proposal, UI-P5) | P2-T09 (2.3) | worker/agents/a04_readiness/ | test_ready_blocked_when_R1_fails … R6 |
| 78 | Result: Ready / Not ready + failed rules; Ready goes to the PMS | RS §5, EV §5 | F1, F11 | — | P2-T13, P2-T14 (2.4, 2.5) | worker/agents/a04_readiness/ | test_ready_twice_same_event_once; checkout-to-ready.spec.ts |

## §5 The 12 agents

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 81 | Only #3, #5, #11 need AI for their main job | AC §6, ARCH §1 | — | — | P4-T01 (4.1) | worker/ai_gateway/ | test_agents_only_via_orchestrator_and_gateway |
| 84 | Only the Orchestrator starts an agent | AC §1 + §7 | F1 | — | P2-T10 (2.4) | worker/orchestrator/ | test_agents_only_via_orchestrator_and_gateway |
| 85 | One input, one output (result or error with reason) | AC §2 | — | — | P2-T10 (2.4) | worker/orchestrator/ | per-agent tests ("Tests:" line under each agent in AC; TP §4.1) |
| 86 | Follow-up work = return an event | EV §3, AC §7 | F1–F6 | — | P2-T04 (2.2) | worker/orchestrator/ (outbox) | test_agents_only_via_orchestrator_and_gateway |
| 87 | Agent changes only its own data; only #4 sets ready | AC §1, RS §5 | F1 | — | P2-T13 (2.4) | worker/agents/ | test_only_agent_4_can_set_ready |
| 88 | Every run logged (masked input, output, time, model, tokens, cost) | ARCH §5, DM §3.7 | all | M-11 | P2-T07 (2.2); P4-T01 (4.1) | db/migrations/ (agent_runs, ai_calls); P2-T07: db/agent_runs.py (no model, tokens, cost yet) | test_agent_run_logged_with_cost; test_logs_have_no_guest_names; P2-T07: tests/test_agent_runs.py |
| 89 | Same event twice never causes double work | EV §1, AC §5.3 | F1, F7 | — | P2-T06 (2.2) | worker/orchestrator/, worker/pms/; P2-T06: db/events.py, db/agent_runs.py | test_webhook_same_event_once (tests/test_events_outbox.py); test_ready_twice_same_event_once; test_same_client_action_id_once |
| 90 | Low AI confidence → "Needs review" for a person | AC §3 (X6) | F2 | S-03 | P4-T02 (4.2) | worker/agents/a03_inspection/ | TP §8 (LLM tests); inspection-review.spec.ts |
| 92 | Main flow: checkout → #2 → #1 → clean → #3 → #4 → PMS | ARCH §3, EV §4 | F1 | S-02, F-01 | P2-T14 (2.5) | worker/orchestrator/ | checkout-to-ready.spec.ts |
| 96–101 | #1 Room Assignment (code, with a reason) | AC #1; rework after a failed inspection: PI-21 (D-007) | F1 | S-01 | P2-T12 (2.4) | worker/agents/a01_assignment/ | supervisor-assign.spec.ts; test_assignment_never_exceeds_limit; test_assignment_skips_absent_staff; test_assignment_does_not_move_room_in_cleaning_without_ok; test_rework_goes_to_same_cleaner (PI-21) |
| 103–107 | #2 Cleaning Priority (code; optional LLM for guest notes) | AC #2 | F1, F8 | E-01, F-03 | P2-T11 (2.4) | worker/agents/a02_priority/ | front-desk.spec.ts; test_priority_flags_room_with_missing_data; test_priority_never_schedules_dnd_or_refused |
| 109–113 | #3 Room Inspection (vision + code) | AC #3 | F2 | S-03, E-03 | P4-T02, P4-T07, P4-T09, P4-T10 (4.2) | worker/agents/a03_inspection/ | inspection-review.spec.ts; test_inspection_unticked_must_do_never_passes; test_inspection_human_required_never_final_pass; 50-photo test (needs the owner's explicit approval first, PI-23) |
| 115–119 | #4 Room Readiness (code only) | AC #4, RS §5 | F1 | — | P2-T09, P2-T13 (2.3, 2.4) | worker/agents/a04_readiness/ | test_only_agent_4_can_set_ready |
| 123–127 | #5 Damage Reporting and Triage (vision + LLM; voice notes; charge drafts) | AC #5 | F3 | E-04, M-10 | P4-T03 (4.3) | worker/agents/a05_damage/ | staff-damage.spec.ts; test_<type>_needs_human_approval (type = guest charge); test_damage_unclear_photo_needs_review; test_damage_never_posts_charge; test_charge_draft_needs_approval |
| 129–133 | #6 Maintenance Coordination (room blocks) | AC #6; block type: PI-22 (D-007) | F3 | T-01–T-05 | P4-T05, P4-T06 (4.4) | worker/agents/a06_maintenance/ | maintenance.spec.ts; test_repair_close_approver_not_requester (approver: PI-08 — open) |
| 137–141 | #7 Linen Inventory (owns the stock count) | AC #7 | F4 | M-08, X-03 | P5-T02 (5.2) | worker/agents/a07_linen/ | test_linen_stock_changes_only_by_movement; ownership rule test (P5-T04, no name yet — TR-P2) |
| 143–147 | #8 Cleaning Supplies | AC #8 | F5 | E-06, M-08 | P5-T05–T08 (5.3) | worker/agents/a08_supplies/ | staff-supplies.spec.ts; stock-alerts.spec.ts |
| 149–153 | #9 Laundry Management (owns batches) | AC #9 | F4 | X-02 | P5-T03 (5.2) | worker/agents/a09_laundry/ | test_laundry_delivered_needs_handover; ownership rule test (P5-T04, no name yet — TR-P2) |
| 157–161 | #10 Staff Performance (formula always shown) | AC #10 | F12 | S-04, M-07 | P6-T01 (6.1) | worker/agents/a10_performance/ | supervisor-workload.spec.ts; test_performance_hidden_from_staff_and_front_desk; test_performance_shows_formula |
| 163–168 | #11 Lost and Found (embeddings + human ID check) | AC #11, DM §5; Front Desk scope: PI-19 (D-007) | F6 | E-07, X-01, M-10 | P6-T02, P6-T03 (6.2) | worker/agents/a11_lost_found/ | test_vector_search_only_own_hotel; test_no_id_image_column_or_upload; test_return_needs_id_check_and_approval |
| 170–173 | #12 Analytics (SQL; AI summary labelled) | AC #12 | F12 | M-09 | P6-T04 (6.3) | worker/agents/a12_analytics/ | test_ai_summary_numbers_all_come_from_sql; analytics.spec.ts |
| 176–181 | Where AI is used (vision, speech, text, embeddings, summaries) | ARCH §1, TS, AC §6 | F2, F3, F6, F10, F12 | — | P4-T01, P4-T11 (4.1) | worker/ai_gateway/ (fake mode in CI) | TP §8 (LLM01, 02, 05, 06, 08, 10; ASI08) |
| 183 | Staff intake (optional): free message → typed request | AC §6, UI §6 | F10 | E-* (intake) | P4-T08 (4.5) | worker/ai_gateway/, api/routers/ | TP §8 (prompt injection) |

## §6 System architecture (Proposal)

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 186 | Web dashboard + phone PWA; all talk only to FastAPI | ARCH §1–2, TS | all | all | P1-T03, P1-T09 (1.2, 1.4) | api/, web/ | seed.spec.ts |
| 187 | Every API call checks role and hotel | PERM §5, API §2.3 | F9 | — | P1-T05, P1-T06 (1.3) | api/ (permission check) | test_every_route_has_permission_check; test_cross_hotel_id_returns_404 |
| 188 | PMS IN (webhook or poll → adapter → events); OUT (write-back) | AC §5, EV §2 + §5, API §4–5 | F1, F11 | — | P2-T06 (2.2); PMS in and out removed with 2.1 (D-020) | worker/pms/ | test_webhook_same_event_once; test_writeback_only_from_status_event |
| 189 | Orchestrator → job queue → workers | ARCH §1 + §3, AC §7 | F1 | — | P2-T05, P2-T10 (2.2, 2.4) | worker/orchestrator/ | test_agents_only_via_orchestrator_and_gateway |
| 190 | PostgreSQL, hotel_id on every row, pgvector | DM §1–6 | — | — | P1-T04, P1-T06 (1.2, 1.3) | db/migrations/ | test_rls_raw_sql_hides_other_hotel |
| 191 | Photo files outside the DB; DB keeps only a link | DM §1, UI §1.5 | F2, F3 | E-03, T-03 | P3-T04 (3.2) | api/ (file storage) | test_no_bytea_or_image_columns; test_stored_photo_has_no_gps_exif; offline-photo.spec.ts ("photos pending" is a Proposal, UI §1) |
| 192 | AI gateway: model, limits, cost, fake mode | ARCH §1, TS | F2, F3 | M-11 | P4-T01, P4-T11 (4.1) | worker/ai_gateway/ | test_agent_run_logged_with_cost |
| 193 | Redis: queue, cache, live updates (queue store: Postgres jobs table, D-023) | TS, API §6 | — | S-02 | P1-T02 (1.1); P2-T05 (2.2) | docker-compose, worker/, db/jobs.py, db/migrations/versions/0005_jobs.py | live-board.spec.ts; tests/test_jobs.py |
| 194 | Notifications: live updates; optional web push | API §6, UI §1.3 | — | S-02, F-01 | P3-T09 (3.4) | api/ (SSE) | live-board.spec.ts; live-reconnect.spec.ts |
| 195 | Monitoring: logs, errors, timings, AI cost per hotel | ARCH §5 | — | M-11 | P1-T08 (1.2); P4-T01 (4.1) | api/logs.py, api/main.py, worker/__main__.py (P1-T08 built) | tests/test_logs.py: test_logs_have_no_guest_names, test_each_request_has_one_id_in_header_and_logs |
| 196 | Times in UTC, shown in hotel time zone; text in translation files | UI §1.4, DM §3.1 | — | A-01 | P7-T01, P7-T02 (7.1) | web/src/i18n/ | i18n.spec.ts |

## §7 Dashboards and applications

Plan line 199: the items come from the brief; what each screen shows is a **Proposal**.

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 202–212 | Manager: 11 items (rooms, cleaning, inspection, ready, maintenance, workload, stock, reports, approvals, AI cost) | UI §3, API §3.11 | F12 | M-01–M-11 | P6-T05 (6.3) | web/src/screens/M-01…M-11 | manager-dashboard.spec.ts; approvals.spec.ts |
| 215–219 | Supervisor: assign, live board, review inspections, workload, delayed | UI §4 | F1, F2 | S-01–S-05 | P3-T09–T11 (3.4); P4-T07 (4.2) | web/src/screens/S-01…S-05 | supervisor-assign, live-board, inspection-review, supervisor-workload, supervisor-delayed (.spec.ts) |
| 222–224 | Front Desk: board, arrivals waiting, rush — plan line 221 says Proposal; plan §10 decision 2 is open | UI §5 | F8 | F-01–F-03 | P3-T12 (3.5) | web/src/screens/F-01…F-03 | front-desk.spec.ts |
| 227–233 | Employee: my rooms, checklist, start/pause/finish, photos, damage, DND, supplies | UI §6 | F1, F3, F5 | E-01–E-06 | P3-T01–T07 (3.1, 3.2) | web/src/screens/E-01…E-06 | staff-my-rooms, staff-clean-room, staff-damage, staff-dnd, staff-supplies (.spec.ts) |
| 236–239 | Maintenance: requests, status, "after" photo, room block | UI §7 | F3 | T-01–T-04 | P4-T06 (4.4) | web/src/screens/T-01…T-04 | maintenance.spec.ts |
| 241 | Phone design: big buttons, many languages, cheap phones, weak Wi-Fi, offline queue, clash rule | UI §1.1–1.2, UI §1.4, RS §7 | F7 | E-* | P3-T08 (3.3); P7-T01 (7.1) | web/src/ (Dexie offline queue), web/src/i18n/ | offline-finish, offline-clash, offline-reload, offline-photo (.spec.ts; "photos pending" is a Proposal, UI §1); i18n.spec.ts; cheap phone: Playwright network throttling + TP-P5 real phone (TP §12) |

## §8 Privacy, security and quality targets

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 244 | Guest data: minimum, masked in logs, fake in tests | DM §7, ARCH §6 | — | — | P1-T08, P1-T07 (1.2, 1.3) | api/logs.py (masking, P1-T08 built); db/seed.py (fake names, @example.test, P1-T07 built) | test_logs_have_no_guest_names; test_no_secret_is_stored_in_plain_text |
| 245 | Photos: rooms only, never people; occupied-room photos only for damage or service issues; kept 90 days | UI §1.5, DM §1; how to enforce "never people": PI-11 (open). "Occupied-room photos only for damage or service": no design yet (gap) | F2, F3 | E-03, A-06 (Proposal, UI-P5) | P3-T04 (3.2); P7-T03 (7.2) | api/ (file storage); retention job | test_stored_photo_has_no_gps_exif; test_inspection_person_in_photo_needs_review; occupied-room rule: no test yet (gap) |
| 246 | Lost & Found: ID check logged, never stored; holding period | AC #11, PERM §3; Front Desk scope: PI-19 (D-007) | F6 | X-01 (ID checked tick, holding reminder); E-07 (found item) | P6-T03 (6.2) | worker/agents/a11_lost_found/ | test_no_id_image_column_or_upload; test_return_needs_id_check_and_approval; holding-period reminder: no test name yet (gap; TP §10 phase 6 lists it) |
| 247 | Staff data: fairness not discipline; formula shown | AC #10 | F12 | S-04, M-07 | P6-T01 (6.1) | worker/agents/a10_performance/ | supervisor-workload.spec.ts |
| 248 | Security: HTTPS, hashed passwords, checks, rate limits, audit, secrets in env, OWASP review | PERM §4–5, API §7, TP §9 | F9 | — | P1-T05 (1.3); P7-T04, P7-T05 (7.2, 7.3); every phase security review | api/ | test_every_route_has_permission_check; test_every_status_change_has_audit_row; security scanners (TP §9); HTTPS, password hashing, rate limits: no test name yet (gap; phase-7 sub-phase 7.2 says "rate limits answer 429") |
| 249 | Quality targets (Proposal): 5 s screen update, low-end phone, AI answer time, every run logged with cost | UI §1.3, TP §6, TP §12 | — | all | P7-T06 (7.3) | — | live-board.spec.ts; TP §6; AI photo answer ≤ 30 s (TP §12, timed in the 50-photo script — needs the owner's explicit approval first, PI-23); low-end phone: network throttling + TP-P5 (TP §12); test_agent_run_logged_with_cost |

## §9 Scope, phases and success measures

Plan line 265 labels the success measures (lines 266–271) **Proposal**.

| Plan line | What | Design | Flow | Screens | Tasks | Planned code | Test |
|---|---|---|---|---|---|---|---|
| 252 | POC scope: 1 hotel, 50 rooms, mock PMS, 12 agents, 5 apps, 2 languages | DM §7, AC §5.6 | all | all | P1-T07 (1.3); all phases | db/seed.py (P1-T07 built), db/migrations/versions/0003_rooms.py, worker/pms/mock/ | test_hotel_a_has_50_rooms_on_3_floors_and_its_people; test_hotel_b_is_small; seed.spec.ts |
| 253 | Not in the POC (real PMS, posting charges, native apps …) | — (only plan line 253; no design doc covers it yet) | — | — | — | — | P7-T10 lists POC-only items |
| 256–263 | Phases 0–7 | [PHASES.md](PHASES.md), docs/phases/phase-N.md | — | — | all | — | `python3 scripts/check_phases.py` |
| 266 | Measure 1: fake checkout → Ready in mock PMS, every step logged | ARCH §3, TP §12 | F1 | — | P2-T14 (2.5) | worker/orchestrator/ | checkout-to-ready.spec.ts |
| 267 | Measure 2: never ready with a failed rule | RS §5, TP §4.1 | F1 | — | P2-T13 (2.4) | worker/agents/a04_readiness/ | test_ready_blocked_when_R1_fails … R6 |
| 268 | Measure 3: every "must never" rule has a passing test | TP §4 | — | — | every phase | tests/ | TP §4.1 + §4.2 (all) |
| 269 | Measure 4: AI photo check ≥ 80% agreement on 50 photos (runs only after the owner's explicit approval, PI-23) | TP §7; photo source: PI-10 (open) | F2 | — | P4-T09, P4-T10 (4.2) | tests/ (photo set) | 50-photo test |
| 270 | Measure 5: AI cost per room per day measured and shown | ARCH §5 | F12 | M-11 | P4-T01 (4.1); P6-T05 (6.3) | db/migrations/ (ai_calls) | test_agent_run_logged_with_cost; manager-dashboard.spec.ts |
| 271 | Measure 6: every screen passes Playwright on desktop and phone | TP §6 + §11 | all | all | P1-T12 (1.4); P3-T13 (3.6); P7-T07 (7.3) | tests/e2e/ | all .spec.ts files |

## §10 Open decisions for the owner

| Plan line | Decision | Where it is tracked | Blocks |
|---|---|---|---|
| 274 | Agent #5 name | Open. Only in the DECISIONS.md "Still open" list (D-006 does not decide it). No PLAN_ISSUES item. | — |
| 275 | Front Desk view | Open. DECISIONS.md "Still open" list; UI §5 and UI §9. Not decided by D-006. Related: PI-06, PI-19. | P3-T12 |
| 276 | First real PMS after the POC | Open. Only in the DECISIONS.md "Still open" list. No PLAN_ISSUES item. | after POC |
| 277 | AI provider(s) | X2 — open (DECISIONS.md "Still open" list); speech-to-text: PI-12 | P4-T01 |
| 278 | Photo storage provider | Open. Only in the DECISIONS.md "Still open" list. No PLAN_ISSUES item. | after POC (POC uses local disk) |
| 279 | Second language | Open. DECISIONS.md "Still open" list; UI §1 (M10, decision 6). No PLAN_ISSUES item. | P7-T01 |
| 280 | Default readiness rules and inspection policy | Open. DECISIONS.md "Still open" list; RS §5; PLAN_ISSUES PI-04, PI-17; related PI-18, PI-21 | P2-T09 |
| 281 | Guest charges: record only in the POC | Open. Only in the DECISIONS.md "Still open" list (D-006 does not decide it). No PLAN_ISSUES item. | P4-T03 |
| 282 | Demo hosting | Open. Only in the DECISIONS.md "Still open" list. No PLAN_ISSUES item. | P7-T08 |
| 284 | Coding starts only after approval | MASTER_PROMPT | P0-T08 |

## Open points (all "Proposal — to decide")

- **TR-P1:** built in P1-T01 (2026-12-08): `api/`, `worker/`, `web/`, `tests/`, `tests/e2e/` exist; `db/` (tables + Alembic migrations) added in P1-T04. Folder list: ARCH §8. Sub-folders are made when the first file needs them.
- **TR-P2:** per-agent test names now exist (the "Tests:" line under each agent in AGENT_CONTRACTS; TP §4.1). The "ownership rule test (P5-T04)" still has no name, and no test checks that #9 never changes stock. Name it when Phase 5 starts.
- **TR-P3:** the §10 rows point to where each decision is tracked. All 9 are still open (DECISIONS.md, D-006 "Still open" list). Most have no PLAN_ISSUES item. Check the exact status in DECISIONS.md and PLAN_ISSUES.md before relying on it.
