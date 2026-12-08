---
name: room-states-and-readiness
description: The room model for this hotel housekeeping project — occupancy, condition, flags, cleaning types, board steps, and readiness rules R1–R6 that only agent #4 may apply. Use this whenever code, a test, a screen or a doc touches a room status, a board column, "Ready", "Pickup", DND, inspection, or PMS write-back of a condition, even for a label change, because one wrong status breaks the front desk's trust.
---

# Room states and readiness

Full detail and the one source of truth: **docs/ROOM_STATES.md**. If this skill and that doc differ, the doc wins; fix this skill. Source: plan §4, D-006.

## Keep room facts separate

Store these apart. Never squash them into one letter code like "VD". Why: codes mean different things in different hotels (research A, A-Q2).

| Fact | Values | Who writes it |
|---|---|---|
| Occupancy | Vacant, Occupied, Due out, Arrival today | **PMS only.** We read it, never write it |
| Condition | Dirty, Pickup, Clean, Inspected, Out of order, Out of service | Us (Ready path only by #4) |
| Flags | DND, Refused, Make up room, Late checkout, Early arrival, VIP | PMS or staff, per docs/ROOM_STATES.md |

Cleaning types: Departure, Stayover, Pickup, Deep. Turndown is **not** in the POC.

**Pickup has one meaning** (D-006 X10), written in docs/ROOM_STATES.md. Use that meaning only. Do not use OPERA's or Cloudbeds' meaning in our code; the PMS adapter maps it.

## Board steps

Pending → Assigned → Cleaning → Inspecting → Ready.
Side states: Paused, Rework, Blocked, DND/Refused.

How board steps map to conditions is **open: PI-01**. Until decided, do not hard-code a mapping outside one function that reads docs/ROOM_STATES.md's table.

## Readiness rules (agent #4 only, code only)

Rules are per hotel and **versioned** (store the version used on every decision). All must pass:

| Rule | Passes when |
|---|---|
| R1 | Task finished and every must-do checklist item ticked |
| R2 | Required photos uploaded |
| R3 | Inspection passed, or skipped by a hotel rule |
| R4 | No open repair that blocks the room |
| R5 | Room is not Out of order / Out of service |
| R6 | Restock items ticked (how it differs from R1: **open PI-17**) |

Output: **Ready** or **Not ready + the list of failed rules**. Never "probably ready". Why: the front desk must see exactly what is missing.

On Ready, send Clean or Inspected to the PMS (a hotel setting). Open items to respect:

- **PI-03 (open):** stayover rooms may end as "Serviced", not Ready.
- **PI-04 (open):** if inspection was skipped, send Clean, never Inspected. Until decided, treat sending "Inspected" after a skipped inspection as a bug.

## Rules you must follow

1. **Only #4 sets Ready.** No endpoint, screen, supervisor button or other agent may write Ready. Why: safety rule 3. Write a test that tries and fails.
2. **No AI in #4.** Not even for a tie-break. Why: safety rule 1.
3. **Every condition change goes to history** with who, when, why and the rule version. Why: safety rule 4.
4. **Never write occupancy back to the PMS.**
5. **Offline clashes** (two changes to one room from phones) follow the single merged rule in docs/ROOM_STATES.md (D-006 O5). Every clash is shown to the supervisor. The exact clock rule is still **open (PI-05)**.
6. **Overrides** of an inspection need a reason and are logged. Whether the manager approves first is **open (PI-07)**.

## Write-back of all 6 conditions

Send all 6 conditions where the PMS supports them (D-006 X5). Mapping per PMS is in the `pms-adapter` skill.

## Tests you must have

- One test per readiness rule failing alone → Not ready with that rule named.
- All rules pass → Ready, PMS write-back queued once.
- Something other than #4 tries to set Ready → refused and logged.
- Rule version stored with the decision.
- Two hotels with different rule sets give different results (seed has 2 hotels, D-006 X3).

Use superpowers `test-driven-development` for the rule engine.
