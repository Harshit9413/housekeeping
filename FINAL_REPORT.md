# Final report — Hotel Housekeeping POC

Date: 2026-12-15. Branch: `phase-3-main`, pushed to GitHub (not yet joined to main).

A POC (proof of concept) is a small working version that shows the idea works.
The owner cut the POC to one demo story (decision D-025). This report says, for
each success measure in the plan, whether we met it, and lists what is "POC only".

## In one minute

- The main story works from start to end: a guest checks out → the system picks
  the order and a cleaner, with a reason → the cleaner cleans → the supervisor
  passes or fails → the room becomes Ready. Every step is saved and logged.
- No room can become Ready while a rule is broken. Tests prove this.
- AI photo check (Step 3) is built: the cleaner takes 5 photos before Finish, and the AI gives the
  supervisor advice (pass or fail, with a reason). A person still makes the final Pass. It runs in
  practice mode (fake AI) by default; the real AI has not yet been tried on 50 photos.
- The real booking system (PMS) is not connected. A "Guest checked out" button stands in for it.
- Tests: **276 server tests pass** and **34 screen tests pass** (desktop and phone size).

## 1. Success measures from the plan

Plan §9 has six success measures. "Met" means a passing test proves it.

| # | Success measure | Result | Proof |
|---|---|---|---|
| 1 | A fake checkout becomes a "Ready" room in the mock PMS, every step logged, no hand-made room list | **Partly met.** Checkout → Ready works, every step is logged, and the agents make the room list. But there is no mock PMS: a button stands in for the checkout, and Ready is not sent back to any PMS. | `tests/test_proof_flow.py`, `test_full_loop_checkout_to_ready`, `test_agent_run_is_logged`, `tests/e2e/cleaning.spec.ts` |
| 2 | No room is ever marked Ready with a failed rule | **Met.** Each rule (R1–R6) is tested alone. Only agent #4 may set Ready. A Pass without a new cleaning does not count. A later Fail or repair takes Ready away. | `tests/test_readiness_rules.py`, `tests/test_readiness.py`, `test_only_agent_4_can_set_ready` |
| 3 | Every "must never" rule has a passing test | **Met for the parts we built.** Not met for agents we did not build. See section 2. | section 2 |
| 4 | AI photo check agrees with a person on at least 80% of 50 photos | **Built, not measured yet.** The photo check works end to end in practice mode (fake AI always says pass). The 50-photo test with the real AI has not been run (it costs money). | `tests/test_photos.py`, `tests/e2e/photos.spec.ts` |
| 5 | AI cost per room per day is measured and shown | **Half met.** Every AI call and its cost is saved (`ai_calls`). It is not yet added up per room per day or shown on a screen. | `tests/test_photos.py` |
| 6 | Every screen passes Playwright tests (automatic screen tests) on desktop and phone sizes | **Met for every screen we built:** login, cleaner phone, supervisor, manager, front desk, admin. The maintenance app was not built. | `tests/e2e/` — 24 tests, each run on desktop and phone |

## 2. "Must never" rules

Each agent in the plan has rules it must never break. We built agents #1, #2 and #4.
Agent #3 now looks at the 5 photos with AI, but only gives advice: the supervisor's Pass/Fail is the final word.

| Agent | Must never | Result | Proof |
|---|---|---|---|
| #1 Room Assignment | Give a cleaner more than their limit | Met | `test_assignment_never_exceeds_limit` |
| #1 | Give work to absent staff | Met | `test_assignment_skips_absent_staff` |
| #1 | Move a room that is being cleaned without the supervisor's OK | Met | `test_assignment_does_not_move_room_in_cleaning_without_ok` |
| #2 Cleaning Priority | Hide a room with missing data | **Not built** (LATER) | — |
| #2 | Schedule a "Do not disturb" or refused-service room | Met (Step 2): the task goes back to waiting and no cleaner gets it, even when rushed, until the sign is cleared | `test_never_schedules_dnd_or_refused`, `test_cleaner_marks_dnd_and_supervisor_clears_it` |
| #2 | Late rooms by guest arrival time | Met (Step 2): the front desk types the next guest's time (no name). A sooner guest is cleaned first, and the board shows **Late** when the room will not be ready in time. A time older than 12 hours is ignored. | `test_sooner_arrival_is_cleaned_first`, `test_late_flag_on_the_board` |
| #6 | Damage report and repair | Met (Step 2, no photo and no AI yet): a cleaner (own room only), supervisor, manager or maintenance picks the damage from a list (no free text, so no guest details). A blocking report takes Ready away. Maintenance or the manager presses **Repair done**: the room becomes dirty and gets a new cleaning, and it is Ready again only after cleaning and checks. | `test_damage_takes_ready_away_and_repair_done_gives_a_new_cleaning`, `test_damage_refusals` |
| #3 Room Inspection (code part) | Pass a room with a must-do item unticked | Met: Finish is refused until every must-do item is ticked | `test_full_loop_checkout_to_ready` (CHECKLIST_OPEN) |
| #3 | Give a final Pass where the hotel needs a person | Met: the AI only advises; only a supervisor can tap Pass, and a Pass over an AI fail needs a written reason | `test_roles_and_hotel_walls`, `tests/test_photos.py` |
| #4 Room Readiness | Mark a room Ready with a needed check missing | Met | `tests/test_readiness_rules.py`, `test_missing_or_unclear_fact_counts_as_failed` |
| #5 to #12 | (their rules) | **Not built** — POC scope (D-025) | — |

## 3. Quality and security targets (plan §8)

| Target | Result |
|---|---|
| Screens update within 5 seconds | **Not met.** Screens refresh every 10 seconds (D-025, point 7). |
| Staff app works on a cheap Android phone on a slow connection | **Not measured.** Tested at phone size only. |
| AI photo check answers within 30 seconds | **Not measured.** Practice mode answers at once; the real AI is stopped after 60 seconds. |
| Every agent run is logged with its cost | **Met.** Every run is logged (`agent_runs`), and every AI call with its cost (`ai_calls`). |
| Passwords and PINs are stored hashed (scrambled, never readable) | Met (`test_no_secret_is_stored_in_plain_text`) |
| Every API checks the role and the hotel | Met (`test_every_route_has_permission_check`, `tests/test_rls.py`) |
| Hotel walls: one hotel never sees another hotel's data | Met (`test_every_hotel_table_has_a_forced_wall` and other hotel-wall tests) |
| Audit log (a record of who changed what) | Met for logins, PIN resets and admin changes. The app cannot delete or change it (`test_audit_log_is_append_only_for_the_app`). |
| Guest data: fake only, no guest names in logs | Met (`test_logs_have_no_guest_names`) |
| Wrong-PIN lock | Met: 5 wrong PINs lock the person for 5 minutes (`test_five_wrong_pins_lock_...`) |
| HTTPS (safe connection) | **Not done.** The POC runs on one computer only. |
| Rate limits (stop too many requests) | **Not done** (LATER). Only the wrong-PIN lock exists. |
| Security review (OWASP Top 10) | **Still to do:** the next code + security review. |

## 4. What is "POC only"

**Stand-ins (work for the demo, must be replaced for a real hotel):**

- The manager's "Guest checked out" button stands in for the real booking system (PMS).
- Ready is shown on screens only. It is not sent back to any PMS.
- The AI photo check only advises; the supervisor's Pass/Fail is the final word. The photo rule (R2) is off in the demo data:
  Admin turns it on in **Readiness rules**. Turning on the AI check needs a database command (no button yet).
- Screens refresh every 10 seconds instead of updating live.
- One demo hotel ("Demo Hotel A", 50 rooms, 3 floors) with fake people and fake data.
- Runs on one computer (`make up`), on http, not https.

**Not built (LATER, after the POC):**

- Real-AI test on 50 photos, AI cost on a screen, damage triage by AI, a full maintenance app, stock, laundry, staff reports, lost and found, full manager dashboard (agents #5 to #12).
- In the priority agent: missing-data flags. Arrival times are typed by hand (no PMS arrivals list yet).
- Working without signal (offline mode).
- A second language.
- Time zones per hotel, deleting old data on time, rate limits.
- Drag to move a room to another cleaner.
- More than one hotel at a time in the demo (Hotel B was removed, D-032).

## 5. How we checked

- `make test`: 276 passed (server tests on a real throwaway database).
- `make e2e`: 34 passed (screen tests: seed logins, cleaning story, front desk, admin, room change, Do not disturb, late rooms, all roles at once, photo check; each on desktop and phone).
- Not done: the demo script was not walked through by hand on a live app. It follows the tested flows.
- Known: in `make check`, the "phase files" step fails because the old phase files moved to `archive/`. This is expected.

## 6. Still open

The plan in `CLAUDE.md`, step by step. **All three steps are done** (Step 3: the owner picked the AI photo check).

1. Finish the current screens work: one code + security review, then a short report to the owner.
2. Fill the demo gaps the owner picks: "Do not disturb" and refused-service buttons, damage report, late rooms by guest arrival time.
3. Then one bigger area, the owner's choice: AI photo check, linen and laundry, lost and found and reports, or the offline phone app.
