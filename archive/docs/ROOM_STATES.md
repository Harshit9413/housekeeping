# Room States

Date: 2026-12-07. Written in easy words.

**Source of truth:** docs/PROJECT_PLAN.md §4 (v2). This file explains it. It does **not** change it.
Anything marked **Proposal — to decide (ID)** is not decided yet. The owner decides.
Decisions used here: D-006 (X5, X10, O5) in docs/DECISIONS.md.

---

## 1. Four separate room facts

A room has four separate facts. We store them apart (research A, A-Q2).
Letter codes like "VD" (vacant dirty) or "OC" (occupied clean) are **only labels on screen**. They mean different things in different hotels, so we never store them.

### 1.1 Occupancy (who is in the room) — comes from the PMS

PMS = Property Management System (the hotel's main booking system). We only **read** occupancy. We never write it back.

| Value | Meaning |
|---|---|
| Vacant | No guest in the room. |
| Occupied (stayover) | A guest is staying another night. |
| Due out | The guest leaves today. |
| Arrival today | A new guest comes today. |

"Due out" and "Arrival today" come from the booking dates (research B, B-Q8).

### 1.2 Condition (how clean the room is) — ours, sent back to the PMS

| Value | Meaning |
|---|---|
| Dirty | Needs cleaning. |
| Pickup | A light touch-up (see §4). |
| Clean | Cleaned, not yet checked by a supervisor. |
| Inspected | Cleaned and checked by a supervisor. |
| Out of order (OOO) | Cannot be used. Taken out of the rooms we can sell. |
| Out of service (OOS) | Can still be sold, but we do not give it to cleaners or guests for now (research A). |

### 1.3 Flags (extra notes on a room)

| Flag | Meaning |
|---|---|
| Do Not Disturb (DND) | The guest does not want anyone to enter. |
| Refused service | The guest said no to cleaning today. |
| Make up room requested (MUR) | The guest asked for cleaning. |
| Late checkout | The guest leaves later than normal. |
| Early arrival | The next guest comes earlier than normal. |
| VIP | Important guest. |

Who owns flags: our app owns them. We read them from the PMS where the PMS has them. We write them back only if the hotel asks (research B, B-Q4).

Facts from research A (OPERA): DND stays on through the night-time "End of Day" step; MUR is cleared at End of Day. Both are cleared at checkout and on a room move.

**Proposal — to decide (A-Q3):** a welfare alert for a long DND (for example 24 hours). Staff **never** enter on their own because of this alert; a person decides.

### 1.4 Cleaning type (what kind of cleaning)

| Type | When |
|---|---|
| Departure | The guest has left. Full clean for the next guest. |
| Stayover | The guest stays. Daily service. |
| Pickup | Light touch-up (see §4). |
| Deep clean | Planned big clean. |

Each type has its own checklist and expected time.
Turndown (evening service) is **later, not in the POC** (POC = proof of concept, the first small test version).

**Proposal — to decide (A-Q6 / research A):** placeholder times — Departure 35 min, Stayover 20 min, Pickup 10 min. Per-hotel settings.

---

## 2. Board flow (the task card on the board)

This is the life of one cleaning **task**, not the room condition.
Main path: Pending → Assigned → Cleaning → Inspecting → Ready.
Side states: Paused, Rework, Blocked (maintenance), DND/Refused, Not ready (Proposal — to decide, see notes).

```mermaid
stateDiagram-v2
    [*] --> Pending : task made (e.g. after checkout)
    Pending --> Assigned : #1 Room Assignment picks a cleaner
    Assigned --> Cleaning : cleaner taps Start
    Cleaning --> Paused : cleaner pauses
    Paused --> Cleaning : cleaner resumes
    Cleaning --> Inspecting : cleaner taps Done
    Inspecting --> Ready : inspection passed and #4 says Ready
    Cleaning --> Ready : inspection skipped by hotel rule and #4 says Ready
    Inspecting --> Rework : inspection failed
    Rework --> Assigned : same task back to the same cleaner via #1 (PI-21)
    Inspecting --> Not_ready : #4 says Not ready (room_not_ready)
    Cleaning --> Not_ready : inspection skipped and #4 says Not ready
    Not_ready --> Ready : failed rules fixed and #4 says Ready
    Pending --> DND_Refused : DND or Refused flag
    Assigned --> DND_Refused : DND or Refused flag
    DND_Refused --> Pending : flag removed
    Cleaning --> Blocked : repair blocks the room
    Inspecting --> Blocked : repair blocks the room
    Paused --> Blocked : repair blocks the room
    Blocked --> Pending : repair_done
    Ready --> [*]
```

Notes:
- #2 Cleaning Priority must **never** plan a DND or Refused room (plan §5).
- If a hotel rule skips inspection, the card goes from Cleaning straight to the readiness check (R3 allows "skipped by hotel rule").
- **Proposal — to decide:** the Not ready state (from the `room_not_ready` event, docs/EVENTS.md) and the Paused → Blocked line are not in the plan. They are added so every event has a place on the board.
- **Accepted (PI-21, D-007):** after a failed inspection, the same task goes back to the same cleaner as "rework" with the failed items listed. The supervisor may reassign.

**Proposal — to decide (PI-03):** for a **stayover** room the last state is **"Serviced"** (cleaning done), not Ready. Ready, and the write-back of Clean/Inspected to the PMS, apply to **vacant** rooms only.

---

## 3. Board step → room condition

### 3.1 Map (Proposal — to decide, PI-01)

| Board step | Room condition |
|---|---|
| Pending | Dirty (or Pickup, if it is a pickup task) |
| Assigned | Dirty (or Pickup) |
| Cleaning | Dirty (or Pickup) |
| Paused | Dirty (or Pickup) |
| Cleaning finished (Inspecting) | Clean |
| Inspection passed | Inspected, only from Clean (a Pass during rework keeps Dirty, ISS-037) |
| Rework | Dirty |
| Blocked | Out of order, or Out of service for a short block (if #6 asks for a block; **PI-22, D-007**) |
| DND/Refused | No change |
| Ready | What #4 Room Readiness decides (Clean or Inspected — a hotel setting) |

**Proposal — to decide (PI-04):** if inspection was skipped, send **Clean**, never Inspected.

### 3.2 Who sets which condition (PI-02: Proposal — to decide; PI-18: accepted, D-007)

| Condition change | Who sets it | Trigger |
|---|---|---|
| → Dirty | Orchestrator | pms.checkout, inspection_failed (rework), repair_done |
| → Clean | Orchestrator (**PI-18, D-007**) | cleaning_done |
| → Inspected | Orchestrator (**PI-18, D-007**) | inspection_passed, only when the room is Clean (ISS-037) |
| → Out of order or Out of service | Orchestrator | room_blocked (asked for by #6). Repair that stops sale → OOO; short block → OOS (**PI-22, D-007**) |
| → Ready (final Clean/Inspected to PMS) | **Only #4 Room Readiness** | room_ready |

Plan §5 rule: "Only #4 marks a room ready." An agent changes only its own data.
PI-02's proposal lists checkout → Dirty, room_blocked → Out of order and repair_done → Dirty. Clean and Inspected set by the Orchestrator: **PI-18, accepted (D-007)** (they are not Ready; only #4 sets Ready).
**Which changes are written back to the PMS (PI-18, D-007):** Clean, Inspected, Out of order / Out of service and Ready. Plan §6 also lists **Dirty**; X5 (D-006) still applies, so our own Dirty (rework, repair_done) is sent where the PMS supports it (D-007 note; the owner can change this).
Every change is saved in `room_status_history` with **who** and **why** (PI-02).

---

## 4. One meaning for "Pickup" (X10 — accepted, D-006)

**Pickup = a light touch-up of a vacant room.**
Example: a room that was cleaned but then briefly used or left empty for a while.

Why this meaning:
- It follows research A, A-Q4.
- It fits OPERA "PU" (Pickup, a light touch-up; optional in OPERA) [research A, S6][S7].
- It fits Cloudbeds `vacantPickup` (research B, B3, B4).
- A stayover clean is already its own cleaning type, so Pickup does not need to cover it.

PMS without a Pickup value (Mews, Apaleo): see §6.
**Proposal — to decide:** for Mews and Apaleo, send **Dirty**, or send nothing.

---

## 5. Readiness rules (R1–R6)

Owner: #4 Room Readiness. **Code only, no AI.**
The rules are set **per hotel** and **versioned** (each change gets a new version number, and each result saves which version was used).

The default set below is from plan §4. Using it as the default is a **Proposal — to decide (plan §10 decision 7)**.

| Rule | Check |
|---|---|
| R1 | The task is finished and every must-do checklist item is ticked. |
| R2 | The required photos are uploaded. |
| R3 | Inspection passed, **or** was skipped by a hotel rule. |
| R4 | No open repair that blocks the room. |
| R5 | The room is not Out of order or Out of service. |
| R6 | Restock items are ticked. |

**Proposal — to decide (PI-17):** restock items are a section of the checklist; R6 checks that section.
**Proposal — to decide (P11):** R2 (photo per room) is a per-hotel setting.
**Built in P2-T09 (owner-approved, D-024):** R1, R4, R5 and R6 are always on; a hotel may switch off only R2 and R3. The newest rule-set version is the active one. Details: docs/research/P2-T09-readiness-rules.md.

Result: **Ready** or **Not ready**, plus the list of rules that failed.
On Ready, the PMS gets **Clean** or **Inspected** (a hotel setting; see PI-04 above).

---

## 6. PMS mapping table (X5 — accepted, D-006)

We send **all 6 conditions** where the PMS supports them (research B, B-Q1).
Source: research B §2.1 (B1–B14). "Own" means our own suggestion, not from the PMS docs.

| Our condition | Mews | Cloudbeds | OPERA Cloud | Apaleo |
|---|---|---|---|---|
| Dirty | `Dirty` via resources/update [B1] | `dirty` via postHousekeepingStatus [B4] | `DI` via putRoomRelatedStatus [B8] | `Dirty` via PUT /operations/v1/units-condition [B12] |
| Pickup | No value. Own: send Dirty or nothing — **Proposal — to decide** | `vacantPickup=true` [B3][B4] | `PU` if the hotel has it switched on [B7] | No value. Own: send Dirty — **Proposal — to decide** |
| Clean | `Clean` | `clean` | `CL` | Own: `CleanToBeInspected` if the hotel inspects, else `Clean` |
| Inspected | `Inspected` | `inspected` only if the setting is on. Docs disagree (B-Q12). Fallback: `clean` | `IP` if switched on | Own: `Clean` |
| Out of order | Resource block (not resources/update) [B1][B2] | Room block, `roomBlocked=true`. Create call **not verified** | postOutOfOrderRooms / putOutOfOrderRooms | Maintenance `OutOfOrder` via POST /operations/v1/maintenances |
| Out of service | `OutOfService` via resources/update | **Not verified** | postOutOfServiceRooms / putOutOfServiceRooms | Maintenance `OutOfService` |

Extra rules (research B):
- An OOO block needs an expected end time (B-Q3).
- Some PMSs set rooms to dirty by themselves (Mews: at check-in, checkout and after 7 vacant days; Cloudbeds: at 2 AM). We must not answer that with another write, so there is no endless loop (B-Q7).
- When we see our own change come back from the PMS (an "echo"), we ignore it.

### 6.1 Occupancy (read only)

| Mews | Cloudbeds | OPERA Cloud | Apaleo |
|---|---|---|---|
| getOccupancyState (beta), or worked out from bookings | `roomOccupied`, plus frontdesk status | getHousekeepingOverview (fields not verified) | Worked out from bookings |

### 6.2 Flags

| Flag | Mews | Cloudbeds | OPERA Cloud | Apaleo |
|---|---|---|---|---|
| DND | Not verified | `doNotDisturb` (read/write) | setGuestHousekeepingServiceRequest DoNotDisturb | Not verified |
| Refused | — | `refusedService` | — | — |
| MUR | — | — | MakeUpRoom | — |

---

## 7. One offline clash rule (O5 — accepted, D-006)

PI-05 and P10 are merged into **one rule**. The merge is accepted. The window size is still open.

Background: a cleaner's phone saves actions while offline and sends them later (research F). Two people may change the same room in that time. Plan §7 says: "the server keeps the latest valid one, and shows the clash to the supervisor."

**The rule:**

1. Every room record has a **version number**. Each phone action says which version it saw (P10).
2. If the version matches, the action is saved. No clash.
3. If the version is old, it is a **clash**. Then:
   - **Which time counts:** the phone's action time, **only if** it is within a small window of the server time. Otherwise the server's receive time (PI-05).
   - **Who wins:** the latest **valid** action wins. "Valid" means it is allowed for that user and that board step.
   - **Nothing is lost:** both actions are kept in `room_status_history`.
   - **Supervisor sees it:** every clash is shown to the supervisor. A real conflict is fixed by the supervisor.

**Proposal — to decide:** window size, for example 2 minutes (research F). Research D suggests 5 minutes for webhook time checks; that is a different check.

For PMS events (not phones): we keep each event ID, and use the PMS time or version to drop older news (research B, B-Q5).

---

## 8. Open points in this file

| ID | What is open |
|---|---|
| PI-01, PI-02, PI-03, PI-04, PI-17 | Proposals above. |
| Plan §10 decision 7 | Default readiness rules and inspection policy. |
| A-Q3 | DND welfare alert and its time. |
| A-Q8 | Inspection sample rate. |
| B-Q3 | OOO end time. |
| B-Q12 | Cloudbeds "inspected". |
| — | Pickup for Mews and Apaleo (Dirty or nothing). |
| — | Clash window size. |
