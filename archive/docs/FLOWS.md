# Flows

Date: 2026-12-07 (fixed 2026-12-08 after review). Written in easy words.

**Source:** docs/PROJECT_PLAN.md (plan) §1, §3, §4, §5, §6, §7, §8; docs/EVENTS.md; docs/AGENT_CONTRACTS.md §5 (PMS adapter), §7 (routing); docs/ROOM_STATES.md; docs/PERMISSIONS.md; docs/UI_SPEC.md (screen IDs); docs/API_SPEC.md; docs/PLAN_ISSUES.md (PI-xx).
A **flow** is the path one piece of work takes, step by step, from the first tap or PMS message to the end.
This file adds no new rules. Every step points to where it comes from. Steps that are not decided say **Proposal — to decide (ID)**. The few new open points found while writing flows have IDs FL-P1 … FL-P7 (list at the end).

How to read the pictures: boxes are steps; `#N` is agent number N; `S-03`, `E-04` etc. are screen IDs from docs/UI_SPEC.md; words on arrows are event names from docs/EVENTS.md.

Every flow follows the same 3 rules (plan §5):
- Only the Orchestrator starts an agent. Agents never call each other; they return an event.
- Every agent run and AI call is logged (`agent_runs`, `ai_calls`); every room change goes to `room_status_history` (ARCHITECTURE §5).
- The same event twice never does the work twice (idempotency key, EVENTS §1).

| # | Flow | Plan source | Built in phase |
|---|---|---|---|
| F1 | Checkout → Ready in the PMS | §5 main flow | 2 (engine), 3 (screens), 4 (AI inspection) |
| F2 | Inspection review | §7.2, §1 rule 2, §5 #3 | 4 |
| F3 | Damage → repair → clean again | §5 #5, #6; §7.4, §7.5 | 3 (form), 4 |
| F4 | Laundry → linen stock | §5 #7, #9 | 5 |
| F5 | Supplies → purchase approval | §5 #8; §7.4 | 3 (form), 5 |
| F6 | Lost and found → return | §5 #11; §8 | 6 |
| F7 | Phone offline + clash | §7 phone design | 3 |
| F8 | Rush this room | §1, §7.3 | 3 |
| F9 | Login | §3, §6 | 1 |
| F10 | Staff intake (optional) | §5 staff intake | 4 |
| F11 | Write-back to the PMS | §6 PMS | 2 |
| F12 | Reports (#10, #12) | §5 #10, #12 | 6 |
| F13 | Short flows for other plan features | §4, §5 #1, #2, §7.2, §7.3, §7.4, §8 | 2–6 |

---

## F1. Checkout → Ready in the PMS (plan §5 main flow)

The full pictures are already in docs/ARCHITECTURE.md §3 (flowchart) and docs/EVENTS.md §4 (sequence). The board states are in docs/ROOM_STATES.md §2. Short version:

1. PMS sends a checkout (webhook). The PMS adapter does these steps **in this order** (AGENT_CONTRACTS §5.1; API_SPEC §4):
   1. Check the signature and the time stamp. Bad → answer `401` and stop.
   2. Save the message in `pms_events` with `INSERT … ON CONFLICT DO NOTHING` (a repeat is saved only once).
   3. In the **same database step** (transaction), write an outbox row with `pms.checkout`.
   4. Answer `200` fast. A repeat also gets `200`, so the PMS stops sending it.

   The message is saved before we answer, so a crash cannot lose a checkout. The catch-up poll (we ask the PMS "what changed?" on a timer) goes through steps 2–3 too, because webhooks can be lost (AGENT_CONTRACTS §5.2; poll interval AC-P4).
2. Orchestrator: room → **Dirty** (PI-02), makes a task, starts #2 Priority, then #1 Assignment → `task_assigned`.
3. Cleaner sees it on **E-01**, taps Start (`cleaning_started`), ticks the checklist (**E-02**), takes photos (**E-03**), taps **Finish** (`cleaning_done`). Finish is refused while a must-do item is open (R1; UI_SPEC §6). Room → **Clean** (PI-02; the Orchestrator sets Clean — **PI-18, D-007**).
   - Pause: the cleaner taps Pause (`cleaning_paused`), board → Paused; Start again → Cleaning (EVENTS §3; ROOM_STATES §2). Pause reason list: UI-P4.
4. Orchestrator starts #3 Inspection (or #4 straight away if the hotel skips inspection — R3). If inspection was skipped, the PMS later gets **Clean**, never Inspected: **Proposal — to decide (PI-04)**.
5. What #3 gives back:
   - **Fail** → room → **Dirty** (ROOM_STATES §3.2) → rework task → #1 again (plan §5 main flow; EVENTS §3). The fail also shows on S-03 for the supervisor (F2). Same task, same cleaner, failed items listed; the supervisor may reassign (**PI-21, D-007**).
   - **Needs review** → F2. A person decides.
   - **Pass**, and the hotel does **not** require a person → room → **Inspected** (PI-02; PI-18, D-007), start #4.
   - **Pass**, and the hotel **does** require a person → this is **not** a final pass. It goes to S-03 and a person gives the final Pass (plan §5 #3 "Must never: give a final Pass where the hotel requires a human"; F2).
6. #4 checks R1–R6 (ROOM_STATES §5). Ready → `room_ready` → outbox → F11. Not ready → `room_not_ready` → the board shows which rules failed.
7. All screens update by SSE in under 5 seconds (plan §8 quality targets — Proposal in the plan).

Stayover rooms end at "Serviced", not Ready: **Proposal — to decide (PI-03)**.

---

## F2. Inspection review (plan §7.2, §1 rule 2, §5 #3)

```mermaid
flowchart TD
    A[#3 Room Inspection] -->|inspection_failed| RW[Rework, same cleaner → #1 at once - F1 step 5, PI-21 D-007]
    A -->|inspection_failed| B[S-03 Review inspections]
    A -->|inspection_needs_review| B
    A -->|AI pass, hotel requires a person - FL-P1| B
    A -->|inspection_passed - no person needed| P[#4 Readiness - see F1]
    B -->|Approve: Pass| HP[Person's Pass - FL-P2]
    HP --> P
    B -->|Approve the fail / Send back| R[Rework → #1 - PI-21 D-007]
    B -->|Override with reason| O[Inspection counts as passed - FL-P2]
    O --> P
    O --> L[audit_log: who, when, reason]
    L --> M[M-10 Approvals inbox: manager reviews afterwards]
```

- "Needs review" = AI score below the hotel's threshold **or** a code rule fired (X6, AGENT_CONTRACTS §3).
- If the AI is down or the hotel's daily AI limit is used up, the result is Needs review, never a guess (fail closed — AGENT_CONTRACTS §2.4 error codes; API_SPEC §3.4).
- The supervisor sees photos and the AI issue list (plan §7.2).
- A Needs-review room can be passed or failed by a person with **Approve** (PERMISSIONS row 14; API `/inspections/{id}/approve`). This is a normal review, not an override.
- **The AI never gives the final Pass where the hotel requires a person** (plan §5 #3 "Must never"; the hotel setting is `inspection_mode`, DATA_MODEL §3.1). When the AI says Pass at such a hotel, the room waits on S-03 for a person's Pass.
  - How #3 sends it there: as `inspection_needs_review` with the reason "person required" — **Proposal — to decide (FL-P1)**.
- After a person's Pass or an override, the Orchestrator needs an event to start #4. Today only `inspection_passed` starts #4 (AGENT_CONTRACTS §7). Proposal: send the same `inspection_passed`, with `source` = `human` or `override` (DATA_MODEL `inspections.source`) — **Proposal — to decide (FL-P2)**.
- A fail starts rework at once (plan §5 main flow; EVENTS §3). If the supervisor later overrides that fail, what happens to the rework task already sent is not written anywhere — **Proposal — to decide (FL-P3)**.
- Override takes effect at once and the manager reviews it later: **Proposal — to decide (PI-07)**.
- The reviewer is not the person who did the override (two-person rule, AGENT_CONTRACTS §4). A hotel with only 1 manager: the Owner/Admin is the second person, else it waits (**PI-20, D-007**).

---

## F3. Damage → repair → clean again (plan §5 #5, #6; §7.4, §7.5)

```mermaid
flowchart TD
    A[E-04 Report damage: item + photo + note or voice] -->|damage_reported| B[#5 Damage Triage]
    B -->|unclear photo| NR[Needs review - a person decides]
    B -->|repair_requested| C[#6 Maintenance]
    B -.->|optional| GC[Guest charge draft]
    GC --> M10[M-10 manager approves - record only in POC]
    C --> T1[T-01 Repairs list for the team]
    T1 --> T2[T-02 Accepted → In progress → Waiting for parts → Done]
    T2 -.->|room must close| BL[T-04 Request room block]
    BL -->|room_blocked| OOO[Room → Out of order; write to PMS - F11]
    T2 -->|hotel needs proof| T3[T-03 After photo]
    T2 -->|no proof| T5[T-05 Close without proof]
    T5 --> MA[Manager approves]
    T3 -->|repair_done| D[Room → Dirty; new cleaning task → #2 → #1]
    MA -->|repair_done| D
```

- Voice notes become text first (speech-to-text through the AI gateway). Provider is open (X2, PI-12).
- #5 never makes or posts a guest charge itself; a person approves (plan §1 rule 2, §5 #5). Posting to the PMS is not in the POC (plan §9).
- #6 never closes a task without proof when the hotel needs proof (plan §5 #6).
- Who approves "close without proof": the manager, in M-10 — **Proposal — to decide (PI-08)**. Approver is not the person who asked (AGENT_CONTRACTS §4); only 1 manager: Owner/Admin approves, else it waits (**PI-20, D-007**).
- **Room block:** the maintenance worker asks on **T-04** (UI_SPEC; plan §7.5 "Request room block"). Two docs differ, still open:
  - Who makes `room_blocked`: EVENTS §3 says #6 Maintenance; API_SPEC §3.5 says the block-request endpoint sends it.
  - Can a Supervisor ask for a block: API_SPEC §3.5 says yes; PERMISSIONS row 20 says no (Manager and Maintenance only).
- Out of order or Out of service for a block: by reason — repair that stops sale → OOO, short block → OOS (**PI-22, D-007**).
- A blocked room fails R4/R5 until the repair is done (ROOM_STATES §5). `repair_done` moves the card Blocked → Pending (ROOM_STATES §2).
- Which of these room changes are written to the PMS: Out of order / Out of service, and Dirty after repair where the PMS supports it (**PI-18, D-007**; X5). Ending the block: see F11.
- OOO end time: open (B-Q3).

---

## F4. Laundry → linen stock (plan §5 #7, #9)

```mermaid
flowchart LR
    A[Dirty linen collected] --> N[X-02 New laundry batch - Manager or Supervisor]
    N --> B[#9 Laundry: batch status]
    B -->|late or short| AL[Delay / shortage alert]
    B --> H{Handover record? who, count, time}
    H -->|no| X[Cannot mark delivered]
    H -->|yes| E[linen_delivered]
    E --> C[#7 Linen Inventory: records the stock movement]
    C --> S[Stock by item and place]
    S -->|below par| PA[Par alert → M-08]
    S --> F[Forecast from PMS occupancy]
```

- A batch is made on screen **X-02** (`POST /laundry/batches`, Manager or Supervisor); the handover is `POST /laundry/batches/{id}/handover` → `linen_delivered` (API_SPEC §3.8; UI_SPEC §8).
- What starts the #9 agent run is not in the routing table (AGENT_CONTRACTS §7). Proposal: a new batch or a status change starts #9 — **Proposal — to decide (FL-P4)**.
- #9 owns batches only. #7 owns all linen stock numbers (plan §5 #7, #9; plan §0 "one source of truth").
- Stock never changes without a recorded movement (plan §5 #7).

---

## F5. Supplies → purchase approval (plan §5 #8; §7.4)

```mermaid
flowchart LR
    A[E-06 Request supplies: item + qty] -->|supply_requested| B[#8 Cleaning Supplies]
    C[Counts and usage] --> B
    B -->|below reorder level| AL[Alert → M-08]
    B --> D[Purchase draft]
    D --> M[M-10 manager approves or rejects]
    M --> L[audit_log]
```

- #8 never orders without a person's approval (plan §5 #8, §1 rule 2).
- The person who decides is not the person who asked (two-person rule, AGENT_CONTRACTS §4; PERMISSIONS §3). A hotel with only 1 manager: Owner/Admin approves, else it waits (**PI-20, D-007**).
- Supervisors cannot approve purchases (plan §3).

---

## F6. Lost and found → return (plan §5 #11; §8)

```mermaid
flowchart TD
    A[E-07 Found item: photo, place, note] -->|item_found| B[#11 Lost and Found]
    G[X-01 Front Desk / Manager: guest loss report] -->|loss_reported| B
    B --> V[pgvector finds close items; code scores them]
    V --> MT[Matches with reasons and score]
    MT --> RR[X-01 Return request - Front Desk or Manager]
    RR --> ID[Person checks guest ID - logs 'ID checked by X', no ID image]
    ID --> MA[M-10 manager approves return]
    B --> HP[Holding period ends → reminder]
    HP --> DS[Item marked disposed]
```

- Screens and APIs: X-01; `POST /lost-items`, `POST /loss-reports`, `GET /loss-reports/{id}/matches`, `POST /lost-items/{id}/return-request` (UI_SPEC §8; API_SPEC §3.9).
- Front Desk may log a found item and ask for a return; a Manager approves (**PI-19, D-007**).
- After the holding period the item status can become `disposed` (DATA_MODEL `lost_items.status`). Who marks it, and how: **Proposal — to decide (FL-P5)**.
- Embeddings first, then code; LLM only if needed: **Proposal — to decide (PI-13)**.
- Only approved roles see photos and guest data (plan §5 #11 privacy; PERMISSIONS §2).
- Never return an item without a person checking ID and approving (plan §5 #11, §1 rule 2). Approver ≠ asker (AGENT_CONTRACTS §4); only 1 manager: Owner/Admin approves, else it waits (**PI-20, D-007**).

---

## F7. Phone offline + clash (plan §7 phone design; ROOM_STATES §7)

```mermaid
flowchart TD
    A[Cleaner taps a button with no signal] --> Q[Saved in the phone's Dexie outbox - with client_action_id and the room version it saw]
    Q --> BD[Badge: Not sent yet N]
    Q -->|signal back| S[Sent to the API]
    S --> V{Version still the same?}
    V -->|yes| OK[Saved]
    V -->|no - 409 clash| T[Pick the time: phone time if within the window, else server time]
    T --> W[Latest valid action wins]
    W --> K[Both actions kept in room_status_history]
    W --> SV[Supervisor sees the clash on S-02]
```

- One merged rule (O5, accepted in D-006). Window size (for example 2 minutes) is open.
- Each queued action has its own `client_action_id` (a unique ID made on the phone), so a resend does nothing twice (UI_SPEC §1.2; API_SPEC §3.3). Dexie outbox and the badge: **Proposal — to decide (research F, UI_SPEC §1.2)**.

---

## F8. Rush this room (plan §1, §7.3)

```mermaid
flowchart LR
    A[F-03 Rush this room + reason] -->|rush_requested| B[#2 Cleaning Priority re-ranks]
    B --> C[#1 Room Assignment]
    C -->|task_assigned| D[Cleaner phone E-01 + board]
```

- Front Desk can ask, but cannot change a room's status (plan §3). "View + rush request only": **Proposal — to decide (PI-06)**.
- Manager and Supervisor may also send a rush (PERMISSIONS row 2; API `/rooms/{id}/rush`). EVENTS §3 lists only Front Desk as the sender; the docs should be aligned.
- #2 never plans a DND or Refused room, even when rushed (plan §5 #2).

---

## F9. Login (plan §3 "Login", §6; PERMISSIONS §4)

```mermaid
flowchart TD
    subgraph Web
        W1[Email + password] --> W2[Argon2id check] --> W3[Session cookie - HttpOnly]
    end
    subgraph Shared phone
        P1[Pick your name - PM-P3] --> P2[Enter PIN] --> P3{Right?}
        P3 -->|yes| P4[Session cookie]
        P3 -->|5 wrong tries - PM-P4| P5[Locked 5 min - PM-P4]
        P5 --> P6[S-06 Supervisor resets PIN]
    end
    W3 --> R[Every API call checks role + hotel; RLS sets the hotel wall]
    P4 --> R
```

- Name list for one hotel's phone: **Proposal — to decide (PM-P3)**.
- 5 wrong PINs → locked 5 minutes: **Proposal — to decide (PM-P4)**.
- Who can reset a PIN: Manager, Supervisor and Admin (**PI-25, D-007**; PERMISSIONS row 24; API_SPEC `/auth/pin-reset`).
- Hotel walls: ARCHITECTURE §4, DATA_MODEL §6.

---

## F10. Staff intake — optional in the POC (plan §5 "Staff intake")

```mermaid
flowchart LR
    A[Cleaner types or speaks: 'bathroom light broken in 304'] --> B[AI gateway: speech-to-text, then text AI]
    B --> C[Typed request: damage / supply / lost item / other]
    C --> D[Shown back to the cleaner]
    D -->|Confirm| E[Orchestrator routes it: F3, F5 or F6]
    D -->|Wrong| F[Cleaner fixes it or cancels]
```

- Nothing happens until the cleaner taps Confirm (plan §5; UI_SPEC §6; API_SPEC §7).
- AI never sets a status here (plan §1 rule 1).
- Damage from intake: EVENTS §3 says `repair_requested` can come from "#5 (or staff intake)", which would skip #5's unclear-photo and guest-charge checks. Proposal: intake damage starts F3 at `damage_reported`, so it always goes through #5 — **Proposal — to decide (FL-P6)**.
- Type "other" has no route yet. Proposal: it goes to the supervisor — **Proposal — to decide (FL-P6)**.

---

## F11. Write-back to the PMS (plan §6 PMS OUT; EVENTS §5; AGENT_CONTRACTS §5.4)

```mermaid
flowchart TD
    A[Status event + outbox row - same database step] --> B[Write-back worker]
    B --> CB{Circuit breaker open?}
    CB -->|yes| WT[Wait, try later]
    CB -->|no| C[PMS adapter call with Idempotency-Key]
    C -->|OK| D[Done; echo from the PMS is ignored]
    C -->|timeout| E1[Retry with the same key]
    C -->|5xx| E[Wait longer each time, with a little randomness - AC-P2]
    C -->|429| F[Wait the retry-after time]
    C -->|401| G[Refresh login once]
    C -->|400| H[No retry; fallback]
    E1 --> RD[Read the PMS status first]
    E --> RD
    F --> RD
    G --> RD
    RD -->|already shows our value| D
    RD -->|not yet| C
    E -->|last try failed| X[pms_writeback_failed → S-02 failure list, retry button - API-P5]
    H --> X
```

- **Which events start a write-back:** `room_ready` and `room_blocked` (AGENT_CONTRACTS §7). X5 (accepted, D-006) says all 6 conditions are sent where the PMS supports them. Which room changes are written back: Clean, Inspected, Out of order / Out of service and Ready; our own Dirty where the PMS supports it (**PI-18, D-007**; X5). The end of a block: see the open list below.
- Ready is sent as Clean or Inspected (hotel setting, plan §4). If inspection was skipped: always Clean — **Proposal — to decide (PI-04)**.
- **Retry waits** (for example 1, 2, 4, 8, 16 s, from research B §5) and the number of tries: **Proposal — to decide (AC-P2)**. Not settled.
- **Before each retry, read the PMS status first.** If it already shows our value, stop (AGENT_CONTRACTS §5.4, research C).
- **One circuit breaker per outside service** (stop calling for a while after many failures) (AGENT_CONTRACTS §5.4, research C).
- When 429 keeps coming, or a second 401 comes after the login refresh, the docs do not say when to give up. Proposal: both count as tries and end in `pms_writeback_failed` after the last try — **Proposal — to decide (FL-P7)**.
- Failure list and retry button on **S-02** (UI_SPEC §4): **Proposal — to decide (API-P5)**.
- Which condition is sent to which PMS: ROOM_STATES §6.
- No endless loop when a PMS sets rooms dirty by itself (B-Q7).

---

## F12. Reports (plan §5 #10, #12)

```mermaid
flowchart LR
    S[Schedule or a manager request] --> Q[SQL makes every number]
    Q --> R[Report with charts → M-09]
    Q -.->|optional, Manager only| AI[AI writes a short text from those numbers only]
    AI --> L[Shown with the label 'AI summary']
```

- Manager sees reports on M-09. Supervisor access to reports: **Proposal — to decide (PM-P1)**. The AI summary is Manager only (API_SPEC §3.11).
- #10 shows the formula for every measure, never ranks people without it, makes no job or discipline decisions, and shows no individual data below supervisor (plan §5 #10, §8). Whether a cleaner sees their own numbers: **Proposal — to decide (PI-09)**.
- #12 never invents a number (plan §5 #12).

---

## F13. Short flows for other plan features

Each line: what starts it → what happens → screen/API. Source in brackets.

- **DND / Refused** (plan §7.4, §5 #2): cleaner taps Mark DND or Mark refused on **E-05** → `POST /rooms/{id}/flags` → card → DND/Refused; #2 never plans it. Flag removed → card → Pending (ROOM_STATES §2).
- **Pause** (plan §7.4): see F1 step 3.
- **Supervisor assignment** (plan §7.2, §5 #1): #1 suggests a cleaner with a reason → **S-01** → supervisor Accepts or drags to another cleaner (`POST /tasks/{id}/assign`). Over the per-person limit → warning, reason required. Moving a room that is being cleaned needs the supervisor's OK (plan §5 #1).
- **Shift start and absence** (plan §5 #1 "Runs"): shift start or an absence → Orchestrator starts #2 then #1 (AGENT_CONTRACTS §7). Absent cleaner's rooms → **S-04** one-click reassign (`POST /workload/reassign-absent`).
- **Delayed tasks** (plan §7.2): **S-05** lists late tasks sorted by guest arrival (`GET /tasks/delayed`); supervisor can open a card or rush it (F8).
- **Arrival expected / late checkout from the PMS** (plan §5 #2 input): `pms.arrival_expected`, `pms.late_checkout` → #2 then #1 re-rank (AGENT_CONTRACTS §7). Both events: **Proposal — to decide (EVENTS §2, B-Q6)**.
- **Front Desk view** (plan §7.3): **F-01** room board with live status and expected ready time; **F-02** arrivals with no ready room yet. Read only (PI-06).
- **AI down or AI limit used up** (plan §5 #3, §8): AI gateway fails or the hotel's daily AI limit is reached → inspection result is Needs review → F2 (AGENT_CONTRACTS §2.4; API_SPEC §3.4). AI cost this month: **M-11**.
- **Loop guard** (AGENT_CONTRACTS §1 rule 12): each event carries `hop_count`; above the limit the chain stops (`LOOP_LIMIT`) and the supervisor is shown it. Limit number: **AC-P1**.
- **Version clash inside the engine** (AGENT_CONTRACTS §2.4): someone changed the room first → `VERSION_CONFLICT` → the job runner re-reads and runs the agent again. Wait times: **AC-P2**.
- **Photo deletion** (plan §8): each photo has `delete_after` (default 90 days, hotel setting `photo_keep_days`, **A-06**). After that date the photo is deleted. What runs the deletion: not designed yet (see "Not yet covered").

### Not yet covered (no flow yet)

These are in the plan or design docs, but no flow is written because the rule itself is still open:
- Stayover, pickup and deep-clean tasks (PI-03; ROOM_STATES §4).
- Out of service, and ending an Out of order block, including telling the PMS (PI-22 and PI-18 decided in D-007; how the block ends is still open; EVENTS `pms.room_unblocked` is inbound only).
- Room move and DND sent by the PMS (`pms.room_move`, `pms.dnd_on/off` — EVENTS §2, B-Q6).
- PMS down for a long time on the way in: only the catch-up poll is designed (AGENT_CONTRACTS §5.2, AC-P4).
- The job that deletes photos after `delete_after` (plan §8).
- Admin setup and readiness-rule versions (A-01 … A-06; UI-P5).
- The 50-photo AI quality test needs the owner's approval first (**PI-23, D-007**).

---

## Open points in this file

From other files (listed in their home files): PI-03, PI-04, PI-06, PI-07, PI-08, PI-09, PI-12, PI-13, PM-P1, PM-P3, PM-P4, API-P5, AC-P1, AC-P2, AC-P4, UI-P4, UI-P5, B-Q3, B-Q6, X2, the offline clash window size.

New, found while writing flows (all **Proposal — to decide**):

| ID | Question | Proposal |
|---|---|---|
| FL-P1 | How does an AI Pass reach a person when the hotel requires a person? | #3 sends `inspection_needs_review` with the reason "person required". |
| FL-P2 | Which event starts #4 after a person's Pass or an override? | The same `inspection_passed`, with `source` = `human` or `override`. |
| FL-P3 | A fail starts rework at once. If the supervisor then overrides the fail, what happens to the rework task? | The rework task is cancelled and logged. |
| FL-P4 | What starts the #9 Laundry agent? | A new batch or a batch status change. |
| FL-P5 | Who marks a lost item `disposed` after the holding period? | A Manager, after the reminder. |
| FL-P6 | Staff intake: does damage skip #5? Where does "other" go? | Damage always goes through #5 (`damage_reported`); "other" goes to the supervisor. |
| FL-P7 | When do repeated 429 or a second 401 give up? | They count as tries and end in `pms_writeback_failed`. |

Cross-doc differences found (not fixed here; FLOWS does not own these files): `room_blocked` producer (EVENTS vs API_SPEC), Supervisor block request (API_SPEC vs PERMISSIONS row 20), rush senders (EVENTS vs PERMISSIONS row 2), ARCHITECTURE.md §4 "answer the PMS first, then do the work" wording.
