# Final report — Hotel Housekeeping POC

Date: 2026-12-17. Branch: `phase-3-main`, pushed to GitHub (not yet joined to main).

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
- Lost and found and a Daily report are built (extra area, after Step 3). Staff log a found item; the
  front desk finds it for a guest; giving it back takes two people (the desk checks the ID and asks, a
  manager approves; never their own request). The desk sees a list of guest loss reports and closes or
  matches them. The Daily report counts one hotel day, and every number shows how it is counted. It sits at the top
  of the manager and supervisor pages, closed until tapped, with a **Last 7 days** chart for 4 numbers (best and worst day, and a table view).
- Guest requests by QR code are built. A guest scans the room's QR code (no app, no login) and asks for
  towels, pillows, a blanket or toiletries; each request goes to the room's cleaner, else the cleaner on shift
  with the fewest open guest requests (a towel run uses no cleaning credits, so a full day still gets someone;
  never a maintenance or desk person), and shows on the supervisor, manager and front desk lists (red after 30
  minutes). "Something is broken" goes to the repair list, shown in a new **Open repairs** card; the manager has
  one **Repair done** button per room there.
- Green option, minibar use and productivity numbers are built (owner's pick, from a look at what other
  hotel products do). A stay-over guest taps **Skip cleaning today** on the QR page: the room's cleaning
  waits for that day (🌿 on the board); at most 2 days in a row, then the room is cleaned. The cleaner logs
  minibar items at Finish; the front desk sees a **Minibar to charge** list (guests who left first) and taps
  **Charged** or **Not charged**. The Daily report adds stay-over vs departure minutes, rooms per hour and
  pass rate per cleaner (always side by side), passed-first-time %, green skips and minibar items.
- The real booking system (PMS) is not connected. A "Guest checked out" button stands in for it.
- Tests: **336 server tests pass**. Screen tests: the earlier **42 pass**, and the new guest QR test passes on desktop and phone (the full screen run was not repeated after it).

## 1. Success measures from the plan

Plan §9 has six success measures. "Met" means a passing test proves it.

| # | Success measure | Result | Proof |
|---|---|---|---|
| 1 | A fake checkout becomes a "Ready" room in the mock PMS, every step logged, no hand-made room list | **Partly met.** Checkout → Ready works, every step is logged, and the agents make the room list. But there is no mock PMS: a button stands in for the checkout, and Ready is not sent back to any PMS. | `tests/test_proof_flow.py`, `test_full_loop_checkout_to_ready`, `test_agent_run_is_logged`, `tests/e2e/cleaning.spec.ts` |
| 2 | No room is ever marked Ready with a failed rule | **Met.** Each rule (R1–R6) is tested alone. Only agent #4 may set Ready. A Pass without a new cleaning does not count. A later Fail or repair takes Ready away. | `tests/test_readiness_rules.py`, `tests/test_readiness.py`, `test_only_agent_4_can_set_ready` |
| 3 | Every "must never" rule has a passing test | **Met for the parts we built.** Not met for agents we did not build. See section 2. | section 2 |
| 4 | AI photo check agrees with a person on at least 80% of 50 photos | **Built, not measured yet.** The photo check works end to end in practice mode (fake AI always says pass). The 50-photo test with the real AI has not been run (it costs money). | `tests/test_photos.py`, `tests/e2e/photos.spec.ts` |
| 5 | AI cost per room per day is measured and shown | **Half met.** Every AI call and its cost is saved (`ai_calls`). It is not yet added up per room per day or shown on a screen. | `tests/test_photos.py` |
| 6 | Every screen passes Playwright tests (automatic screen tests) on desktop and phone sizes | **Met for every screen we built:** login, cleaner phone, supervisor, manager, front desk, admin, lost and found, daily report. The maintenance app was not built. | `tests/e2e/` — 21 tests, each run on desktop and phone |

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
| #6 | Damage report and repair | Met (Step 2): a cleaner (own room only), supervisor, manager or maintenance picks the damage from a list (no free text, so no guest details). A blocking report takes Ready away. The app gives it at once to a free maintenance person (no open repair), or it waits for the next free one; the manager can change who. That person presses **Start**, takes a photo and presses **Fixed**; agent #6 writes a short AI summary of the photo (advice only); the supervisor or the manager then presses **Good work** or **Not fixed** (back to the same person), and the daily report shows it. When it is fixed, the room becomes dirty and gets a new cleaning, and it is Ready again only after cleaning and checks. | `test_damage_takes_ready_away_and_repair_done_gives_a_new_cleaning`, `test_damage_refusals`, `tests/test_repairs_api.py`, `tests/e2e/repairs.spec.ts` |
| #3 Room Inspection (code part) | Pass a room with a must-do item unticked | Met: Finish is refused until every must-do item is ticked | `test_full_loop_checkout_to_ready` (CHECKLIST_OPEN) |
| #3 | Give a final Pass where the hotel needs a person | Met: the AI only advises; only a supervisor can tap Pass, and a Pass over an AI fail needs a written reason | `test_roles_and_hotel_walls`, `tests/test_photos.py` |
| #4 Room Readiness | Mark a room Ready with a needed check missing | Met | `tests/test_readiness_rules.py`, `test_missing_or_unclear_fact_counts_as_failed` |
| Lost and found (no AI) | Give an item back on one person's word | Met: the front desk ticks "I checked the guest's ID" and asks; a manager (never the same person) approves. The screen hides **Approve** on your own request. In a hotel with one manager, an admin approves or rejects a return that manager asked for (an admin cannot decide other returns). A rejected request keeps the item, and the desk can ask again. | `tests/test_lost_found_api.py`, `tests/e2e/lostfound.spec.ts` |
| Lost and found | Throw an item away too early | Met: disposal only after the holding time (30 days, valuables 90), by a manager, never while a return waits. The database refuses it too. | `tests/test_lost_found_db.py`, `tests/test_lost_found_api.py` |
| Lost and found | Keep guest details or ID photos | Met: only the booking reference is kept (no name, phone or email; letters, numbers, `-`, `_`, `/`, at most 50; it is not copied into the history); the screens warn never to photograph an ID; item photos have their hidden data (EXIF) removed and only the front desk and manager can open them; cleaners and supervisors never see the booking reference. | `tests/test_lost_found_api.py` |
| Daily report | Show a number without saying how it is counted | Met: every number comes with its formula, counted from the saved events for one day in the hotel's own time zone. Checked by hand against a small set of events. | `tests/test_reports_api.py`, `tests/e2e/lostfound.spec.ts` |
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
| Audit log (a record of who changed what) | Met for logins, PIN resets, admin changes and every lost-and-found step (the admin can read an item's history). The app cannot delete or change it (`test_audit_log_is_append_only_for_the_app`). |
| Guest data: fake only, no guest names in logs | Met (`test_logs_have_no_guest_names`) |
| Wrong-PIN lock | Met: 5 wrong PINs lock the person for 5 minutes (`test_five_wrong_pins_lock_...`) |
| HTTPS (safe connection) | **Not done.** The POC runs on one computer only. |
| Rate limits (stop too many requests) | **Not done** (LATER). Only the wrong-PIN lock exists. |
| Security review (OWASP Top 10) | **Done for lost and found and the daily report** (2026-12-16) and **for guest requests** (2026-12-17): no blockers. One leak was found and fixed (a supervisor could open an item photo through the cleaning-photo link). Open points are in section 4. |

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

- Real-AI test on 50 photos, AI cost on a screen, damage triage by AI, maintenance extras (planned maintenance, repeat-repair numbers), stock of minibar goods and supplies, full manager dashboard (agents #5 to #12). Lost and found has no AI matching (plain points: same room, found near the date, shared words).
- In the priority agent: missing-data flags. Arrival times are typed by hand (no PMS arrivals list yet).
- Working without signal (offline mode).
- A second language.
- Deleting old data on time. Today booking references and item photos are kept forever, and room photos too
  (the admin's "keep photos" days setting, default 90, is not used by any code yet). Proposal, the owner picks
  the number of days: N days after an item is given back or thrown away, blank its booking reference (item and
  guest report) and delete its photos; keep the item row, dates and history. Blanking a guest report's
  reference needs one small database permission change. Rate limits.
- Room photos (cleaning photo check) still save the file before the database save, so a failed save can leave a
  stray file. Item photos were fixed; room photos were left alone (other feature).
- Small lost and found points from the security review, left open: the admin check looks at the asker's role
  today, not their role when they asked; a guest report can be matched to an item of another kind; a manager can
  reject (cancel) their own return request; if saving an item photo file fails, the photo still counts toward the
  5 and shows as missing (upload it again); the "no ID photo" rule is only enforced for documents.
- Guest requests: one QR code per room, not per stay (a past guest who kept the link can see whether the room
  is taken and what the new guest asked for, and send requests; the admin's **New QR code** stops it). A limit of 10 requests per room per hour, no limit per
  internet address. No push alert or sound: staff see a request when their list refreshes. Guest page in English only.
- Green option: no reward for the guest (no points or vouchers), thank-you text only. Undoing it a few
  seconds after turning it on can say "try again" (the worker has not caught up yet). Undo does not reset the
  2-days-in-a-row count. Green skips counts rooms where green was turned on, even if undone later. The QR code is
  per room, so a past guest who kept the link could turn green on (at most 2 days; the board shows 🌿, and the admin's
  **New QR code** stops it). **Owner decision:** keep this, or give each stay a new code at checkout. A rework
  after a failed inspection on a green day waits until the next day.
- Minibar: a fixed list of 6 items, no prices, no stock count, and nothing is sent to a PMS: the front desk
  charges in the PMS by hand and then taps **Charged**. "Charged" or "Not charged" is saved on the row but not as
  an event, so the daily report does not count charged against not charged yet.
- Productivity: no targets and no ranking (benchmarks found on the web disagree). Minutes are Start to Finish,
  breaks included. Cleanings saved before this work have no type, so they are left out of the stay-over and
  departure averages. Speed and pass rate per cleaner are staff data: they belong in the staff privacy note (India DPDP).
- Drag to move a room to another cleaner.
- More than one hotel at a time in the demo (Hotel B was removed).

## 5. How we checked

- `make test`: 336 passed (server tests on a real throwaway database), after the green option, minibar and productivity work (2026-12-17).
- `make e2e`: 42 passed (screen tests: seed logins, cleaning story, front desk, admin, room change, Do not disturb, late rooms, all roles at once, photo check, lost and found, cleaner logs a found item, one-manager hotel, daily report; each on desktop and phone). Run before guest requests.
- `tests/e2e/guest.spec.ts`: 2 passed (2026-12-17; admin QR code, guest asks for towels, supervisor sees who got it, cleaner taps Done, front desk list empty, "Something is broken" on Open repairs).
- Security review of the green option, minibar and productivity work (2026-12-17): no blockers. Fixed after it:
  a second Finish after a failed inspection saved the minibar items again, so the guest could be charged twice
  (now one row per item per cleaning; test `test_rework_finish_does_not_charge_twice`). Also fixed: the 6 minibar
  counters on the cleaner screen counted as "status" messages, which confused screen readers and the screen test.
  Not run: `npm audit` (needs the internet): `cd web && npm audit --omit=dev`.
- Security review of guest requests (2026-12-17): no blockers. Open point: a past guest who kept the QR link (see section 4).
- One code review and one security review of lost and found and the daily report (2026-12-16). Fixed after it: the photo leak above, late rooms counting the earlier guest's arrival time, items with a return waiting still offered as matches, the "keep until" date in UTC instead of hotel time.
- Second round (2026-12-16, owner's points): admin decides a manager's return, Approve hidden on your own request,
  guest loss report list, booking reference check, photo link shows at once, item photo file written only after
  the save, more other-hotel tests (approve and loss reports), the cleaner screen test moved to the lost and found
  file. Security review repeated: no blockers. Fixed after it: rejecting a return now puts the guest's loss report
  back on the open list (before, it stayed "matched" for good); booking references are hidden in the server log.
  Small points left open (see section 4).
- Not done: the demo script was not walked through by hand on a live app. It follows the tested flows.
- Known: in `make check`, the "phase files" step fails because the old phase files moved to `archive/`. This is expected.

## 6. Still open

The plan in `CLAUDE.md`, step by step. **All three steps are done** (Step 3: the owner picked the AI photo check). Lost and found and the daily report were added after that.

1. Finish the current screens work: one code + security review, then a short report to the owner.
2. Fill the demo gaps the owner picks: "Do not disturb" and refused-service buttons, damage report, late rooms by guest arrival time.
3. Then one bigger area, the owner's choice: AI photo check, linen and laundry, lost and found and reports, or the offline phone app.
