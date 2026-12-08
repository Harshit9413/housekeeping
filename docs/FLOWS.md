# Flows

Date: 2026-12-07. Written in easy words.

**Source:** docs/PROJECT_PLAN.md (plan) §1, §3, §4, §5, §6, §7, §8; docs/EVENTS.md; docs/AGENT_CONTRACTS.md §7 (routing); docs/ROOM_STATES.md; docs/PERMISSIONS.md; docs/UI_SPEC.md (screen IDs); docs/PLAN_ISSUES.md (PI-xx).
A **flow** is the path one piece of work takes, step by step, from the first tap or PMS message to the end.
This file adds no new rules. Every step points to where it comes from. Steps that are not decided say **Proposal — to decide (ID)**.

How to read the pictures: boxes are steps; `#N` is agent number N; `S-03`, `E-04` etc. are screen IDs from docs/UI_SPEC.md; words on arrows are event names from docs/EVENTS.md.

Every flow follows the same 3 rules (plan §5):
- Only the Orchestrator starts an agent. Agents never call each other; they return an event.
- Every agent run and AI call is logged (`agent_runs`, `ai_calls`); every room change goes to `room_status_history` (ARCHITECTURE §5).
- The same event twice never does the work twice (idempotency key, EVENTS §1).

| # | Flow | Plan source | Built in phase |
|---|---|---|---|
| F1 | Checkout → Ready in the PMS | §5 main flow | 2 (engine), 3 (screens), 4 (AI inspection) |
| F2 | Inspection review | §7.2, §1 rule 2 | 4 |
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

---

## F1. Checkout → Ready in the PMS (plan §5 main flow)

The full pictures are already in docs/ARCHITECTURE.md §3 (flowchart) and docs/EVENTS.md §4 (sequence). The board states are in docs/ROOM_STATES.md §2. Short version:

1. PMS sends a checkout (webhook, or the catch-up poll). The adapter answers "received" first, then makes `pms.checkout` (AGENT_CONTRACTS §5.1–5.3).
2. Orchestrator: room → **Dirty** (PI-02), makes a task, starts #2 Priority, then #1 Assignment → `task_assigned`.
3. Cleaner sees it on **E-01**, taps Start (`cleaning_started`), ticks the checklist (**E-02**), takes photos (**E-03**), taps Done (`cleaning_done`). Room → **Clean** (PI-02).
4. Orchestrator starts #3 Inspection (or #4 straight away if the hotel skips inspection — R3).
5. Fail → rework task → #1 again. Needs review → F2. Pass → room → **Inspected**, start #4.
6. #4 checks R1–R6 (ROOM_STATES §5). Ready → `room_ready` → outbox → F11. Not ready → `room_not_ready` → the board shows which rules failed.
7. All screens update by SSE in under 5 seconds (plan §8 quality targets).

Stayover rooms end at "Serviced", not Ready: **Proposal — to decide (PI-03)**.

---

## F2. Inspection review (plan §7.2, §1 rule 2)

```mermaid
flowchart TD
    A[#3 Room Inspection] -->|inspection_failed| B[S-03 Review inspections]
    A -->|inspection_needs_review| B
    A -->|inspection_passed| P[#4 Readiness - see F1]
    B -->|Approve the fail| R[Rework task → #1]
    B -->|Send back| R
    B -->|Override with reason| O[Inspection counts as passed]
    O --> P
    O --> L[audit_log: who, when, reason]
    L --> M[M-10 Approvals inbox: manager reviews afterwards]
```

- "Needs review" = AI score below the hotel's threshold **or** a code rule fired (X6, AGENT_CONTRACTS §3).
- The supervisor sees photos and the AI issue list (plan §7.2).
- Override takes effect at once and the manager reviews it later: **Proposal — to decide (PI-07)**.
- AI never passes or fails a room alone where it is unsure (plan §5 #3 "Must never").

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
    C -.->|room must close| BL[T-04 Block room]
    BL -->|room_blocked| OOO[Room → Out of order; write to PMS - F11]
    T1 --> T2[T-02 Accepted → In progress → Waiting for parts → Done]
    T2 -->|hotel needs proof| T3[T-03 After photo]
    T2 -->|no proof| T5[T-05 Close without proof]
    T5 --> MA[Manager approves]
    T3 -->|repair_done| D[Room → Dirty; new cleaning task → #2 → #1]
    MA -->|repair_done| D
```

- Voice notes become text first (speech-to-text through the AI gateway). Provider is open (X2, PI-12).
- #5 never makes or posts a guest charge itself; a person approves (plan §1 rule 2, §5 #5). Posting to the PMS is not in the POC (plan §9).
- #6 never closes a task without proof when the hotel needs proof (plan §5 #6).
- Who approves "close without proof": the manager, in M-10 — **Proposal — to decide (PI-08)**.
- A blocked room fails R4/R5 until the repair is done (ROOM_STATES §5).
- OOO end time: open (B-Q3).

---

## F4. Laundry → linen stock (plan §5 #7, #9)

```mermaid
flowchart LR
    A[Dirty linen collected] --> B[#9 Laundry: batch status]
    B -->|late or short| AL[Delay / shortage alert]
    B --> H{Handover record? who, count, time}
    H -->|no| X[Cannot mark delivered]
    H -->|yes| E[linen_delivered]
    E --> C[#7 Linen Inventory: records the stock movement]
    C --> S[Stock by item and place]
    S -->|below par| PA[Par alert → M-08]
    S --> F[Forecast from PMS occupancy]
```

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
- The person who decides is not the person who asked (two-person rule, AGENT_CONTRACTS §4; PERMISSIONS §3).
- Supervisors cannot approve purchases (plan §3).

---

## F6. Lost and found → return (plan §5 #11; §8)

```mermaid
flowchart TD
    A[E-07 Found item: photo, place, note] -->|item_found| B[#11 Lost and Found]
    G[Front Desk / Manager: guest loss report] -->|loss_reported| B
    B --> V[pgvector finds close items; code scores them]
    V --> MT[Matches with reasons and score]
    MT --> RR[Return request]
    RR --> ID[Person checks guest ID - logs 'ID checked by X', no ID image]
    ID --> MA[M-10 manager approves return]
    B --> HP[Holding period ends → reminder]
```

- Embeddings first, then code; LLM only if needed: **Proposal — to decide (PI-13)**.
- Only approved roles see photos and guest data (plan §5 #11 privacy; PERMISSIONS §2).
- Never return an item without a person checking ID and approving (plan §5 #11, §1 rule 2).

---

## F7. Phone offline + clash (plan §7 phone design; ROOM_STATES §7)

```mermaid
flowchart TD
    A[Cleaner taps a button with no signal] --> Q[Saved on the phone queue - with the room version it saw]
    Q -->|signal back| S[Sent to the API]
    S --> V{Version still the same?}
    V -->|yes| OK[Saved]
    V -->|no - clash| T[Pick the time: phone time if within the window, else server time]
    T --> W[Latest valid action wins]
    W --> K[Both actions kept in room_status_history]
    W --> SV[Supervisor sees the clash on S-02]
```

- One merged rule (O5, accepted in D-006). Window size (for example 2 minutes) is open.
- Each queued action has its own idempotency key, so a resend does nothing twice (EVENTS §3).

---

## F8. Rush this room (plan §1, §7.3)

```mermaid
flowchart LR
    A[F-03 Rush this room + reason] -->|rush_requested| B[#2 Cleaning Priority re-ranks]
    B --> C[#1 Room Assignment]
    C -->|task_assigned| D[Cleaner phone E-01 + board]
```

- Front Desk can ask, but cannot change a room's status (plan §3). "View + rush request only": **Proposal — to decide (PI-06)**.
- #2 never plans a DND or Refused room, even when rushed (plan §5 #2).

---

## F9. Login (plan §3 "Login", §6; PERMISSIONS §4)

```mermaid
flowchart TD
    subgraph Web
        W1[Email + password] --> W2[Argon2id check] --> W3[Session cookie - HttpOnly]
    end
    subgraph Shared phone
        P1[Pick your name] --> P2[Enter PIN] --> P3{Right?}
        P3 -->|yes| P4[Session cookie]
        P3 -->|5 wrong tries| P5[Locked 5 min]
        P5 --> P6[S-06 Supervisor resets PIN]
    end
    W3 --> R[Every API call checks role + hotel; RLS sets the hotel wall]
    P4 --> R
```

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

---

## F11. Write-back to the PMS (plan §6 PMS OUT; EVENTS §5)

```mermaid
flowchart TD
    A[Room change + outbox row - same database step] --> B[Write-back worker]
    B --> C[PMS adapter call with Idempotency-Key]
    C -->|OK| D[Done; echo from the PMS is ignored]
    C -->|timeout / 5xx| E[Retry after 1, 2, 4, 8, 16 s]
    C -->|429| F[Wait the retry-after time]
    C -->|401| G[Refresh login once]
    C -->|400| H[No retry; fallback]
    E -->|still failing| X[pms_writeback_failed → supervisor's failed list]
    E --> C
    F --> C
    G --> C
```

- Which condition is sent to which PMS: ROOM_STATES §6.
- No endless loop when a PMS sets rooms dirty by itself (B-Q7).

---

## F12. Reports (plan §5 #10, #12)

```mermaid
flowchart LR
    S[Schedule or a manager request] --> Q[SQL makes every number]
    Q --> R[Report with charts → M-09, S-04]
    Q -.->|optional| AI[AI writes a short text from those numbers only]
    AI --> L[Shown with the label 'AI summary']
```

- #10 shows the formula for every measure, never ranks people without it, makes no job or discipline decisions, and shows no individual data below supervisor (plan §5 #10, §8). Whether a cleaner sees their own numbers: **Proposal — to decide (PI-09)**.
- #12 never invents a number (plan §5 #12).

---

## Open points in this file

PI-03, PI-06, PI-07, PI-08, PI-09, PI-12, PI-13, B-Q3, X2, the offline clash window size. All are listed in their home files; nothing new is opened here.
