# Plan Issues

Gaps or unclear points found in docs/PROJECT_PLAN.md (v2).
Every "Proposed fix" is a **proposal / to decide**. The plan is NOT changed until the owner says yes.

Status: open / accepted / rejected / changed

| ID | Where in plan | What is unclear | Proposed fix (proposal) | Status |
|----|---------------|-----------------|-------------------------|--------|
| PI-01 | §4 board flow vs §4 condition | The board has 5 steps (Pending → … → Ready). The room condition has 6 values (Dirty … Out of service). The plan does not say how one maps to the other. | Pending/Assigned/Cleaning = Dirty (or Pickup). Cleaning finished = Clean. Inspection passed = Inspected. Ready = what #4 decides. Write the full table in ROOM_STATES.md. | open |
| PI-02 | §5 "an agent changes only its own data" | Only #4 sets "ready". But who sets the other conditions? E.g. Dirty after a checkout, Clean after cleaning, Out of order after a repair block, and back after the repair is done. | The Orchestrator sets non-ready conditions from events (checkout → Dirty, room_blocked → Out of order, repair_done → Dirty). Only #4 sets Ready. Every change goes to room_status_history with who and why. | open |
| PI-03 | §4 readiness, §5 main flow | Does "Ready" apply to stayover rooms? A guest is still in the room, so it is not "ready for a new guest". | For stayover rooms, the end state is "Serviced" (cleaning done), not Ready. Ready (and PMS write-back as Clean/Inspected) applies to vacant rooms. | open |
| PI-04 | §4 R3 + "Ready → PMS as Clean or Inspected" | If inspection is skipped by a hotel rule (trusted staff, sample checks), sending "Inspected" to the PMS would be untrue. | When inspection was skipped, always send "Clean", never "Inspected". | open |
| PI-05 | §7 offline clash rule | "The server keeps the latest valid one." Latest by phone clock or by server receive time? Phone clocks can be wrong. | Use the phone's action time, but only if it is within a small window of server time; otherwise use server time. Every clash is shown to the supervisor. | open |
| PI-06 | §3 Front Desk, §7.3 | Front Desk is called "read-only", but it can send a "rush this room" request. | Call it "view + rush request only". Front Desk can never change a room status. | open |
| PI-07 | §1 rule 2, §7.1, §7.2 | Inspection override: the supervisor does "Override with reason" (§7.2), but the manager's approvals inbox also lists "inspection overrides" (§7.1). Does an override need a second approval? | Supervisor override takes effect right away (with reason, logged). The manager sees it in the inbox to review afterwards, not to approve first. | open |
| PI-08 | §1 rule 2, §5 #6 | "Closing a repair without evidence" needs a person's approval. The plan does not say who, and it is not in the approvals inbox list. | Manager approves it in the approvals inbox. Add it to the §7.1 inbox list. | open |
| PI-09 | §3 Staff, §5 #10 | Can a cleaner see their own performance numbers? "Cannot see other people's data" suggests yes to own; #10 says no individual data below supervisor. | POC: staff see only their own task list and times, not performance measures. | open |
| PI-10 | §9 success measure (50-photo set) | Where do the 50 labelled photos come from, and who labels them? Licence of the photos? | We take our own photos of a real or mock room, or use photos with a clear free licence. The owner (or a named person) labels them. Record the source of every photo. | open |
| PI-11 | §8 "never people" in photos | There is no way stated to enforce "rooms only, never people". | Show a reminder on the camera screen. The vision check flags photos that show a person; flagged photos are deleted and not stored. | open |
| PI-12 | §5 AI use, §10 decision 4 | Voice notes need speech-to-text. To check in research E: Anthropic may not offer speech-to-text, so a second provider may be needed. | Research E compares options. The owner picks in open decision 4. | open |
| PI-13 | §5 #11 | Matching is "embeddings or LLM". Not decided. | Embeddings (pgvector) first to find candidates, then code scores them. LLM only if research shows it is needed. | open |
| PI-14 | §9 POC scope (50 rooms, 3 floors) | 50 rooms do not split evenly over 3 floors. | 17 + 17 + 16 rooms. | open |
| PI-15 | §5 #1 input "room credits by room type" | No table for room types or credits is in the data-model list (master prompt §9). | Add a room_types table with credits per cleaning type and expected minutes. | open |
| PI-16 | §5 #6 input "teams, skills" | No table for maintenance teams or skills in the data-model list. | Add maintenance_teams and staff skills (simple list) to the data model. | open |
| PI-17 | §4 R1 vs R6 | Restock items (R6) may simply be checklist items, which R1 already checks. | Keep R6 as a separate rule, but restock items are a checklist section. R6 checks that section. | open |
