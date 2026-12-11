# Hotel Housekeeping Intelligence Platform — Project Plan v2

Dec 7, 2026 · v2 replaces the Dec 5 plan · Items marked (Proposal) need owner approval.

## 0. What changed in v2
- Two-way PMS link: "ready" goes back to the PMS, so the front desk sees it where they work.
- New Front Desk view (read-only). (Proposal)
- New section 4: room states (stayover, DND, out of order, late checkout) and per-hotel readiness rules.
- Agents never call each other. They return events and the Orchestrator routes them.
- Safety rules rewritten to match how AI is really used.
- Guest-charge, voice-note, offline-clash and lost-item ID flows are now defined.
- Linen vs Laundry ownership fixed (one source of truth for stock).
- New sections: privacy & security, POC scope & phases, success measures, open decisions.

## 1. The product in simple words
A smart control room for hotel housekeeping. It knows every room's state, gives cleaners the right rooms in the right order, and tells the front desk (inside the PMS and on screen) and the manager the moment a room is ready.

Who sees what:
- Manager (web): rooms, problems, workload, stock, reports, approvals
- Supervisor (web, also tablet): assign staff, watch progress, review inspections
- Front Desk (web, read-only): live room status, expected ready time, "rush this room" request
- Staff (phone): next room, checklist, photos, damage and supply requests
- Maintenance (phone): repairs, updates, completion photos

Four safety rules:
1. AI only reads messy input (free text, voice notes, photos) and writes summaries from numbers made by code. AI never sets a room status, a number, a stock level, or a decision.
2. A person approves sensitive actions: guest charges, lost-item returns, purchase orders, inspection overrides, and closing a repair without evidence where the hotel requires evidence.
3. A room is "ready" only when every fixed rule for that hotel passes. Code only. Only Room Readiness (#4) can set it.
4. Everything is traceable: every change records who or what did it, when, and why.

## 2. Business problems it solves
- Room lists made by hand, uneven work → Room Assignment (#1), Staff Performance (#10)
- No cleaning order, early guests wait → Cleaning Priority (#2), Front Desk "rush" request
- Stayover rooms, DND and refused service not tracked → room states (section 4), Cleaning Priority (#2)
- Front desk can't see progress → status sent back to the PMS, Front Desk view, live updates
- Quality checks from memory → Room Inspection (#3), checklists
- Damage told by mouth, repairs forgotten → Damage Reporting and Triage (#5), Maintenance Coordination (#6)
- Room marked ready too early → Room Readiness (#4) (fixed rules, no AI)
- Linen and supplies run out → Linen Inventory (#7), Cleaning Supplies (#8), Laundry Management (#9)
- Laundry status unknown → Laundry Management (#9)
- Lost items handled loosely → Lost and Found (#11) (human ID check)
- No useful reports → Housekeeping Analytics (#12)

Who benefits: managers (one live view), supervisors (no hand-made lists), front desk (knows when to hand over keys), cleaners (a clear list), maintenance (clear requests with photos), guests (clean rooms on time).

Any country: many languages, each hotel's time zone, any PMS through adapters.

## 3. Users, roles and login
- Manager: everything for their hotel, approvals, settings, reports.
- Supervisor: assign and reassign, review inspections, send back for rework, see workload. Cannot approve purchases or guest charges.
- Front Desk: see the room board, request "rush this room". Cannot change room status or see staff performance.
- Housekeeping staff: own rooms, checklists, photos, damage/supply/lost-item reports. Cannot see other people's data.
- Maintenance: own repair tasks, status, photos, "block room" request. Cannot change cleaning status.
- Admin (setup only): hotels, users, rules.

Login: email + password on web; a short PIN + name picker on shared staff phones.
Every record belongs to one hotel (hotel_id). A user only ever sees their own hotel's data.

## 4. Room states and readiness rules (new)
Each room has two parts:
- Occupancy (from the PMS): Vacant, Occupied (stayover), Due out, Arrival today
- Condition (ours, sent back to the PMS): Dirty, Pickup (touch-up), Clean, Inspected, Out of order, Out of service

Service flags: Do Not Disturb, Refused service, Make up room requested, Late checkout, Early arrival, VIP.

Cleaning types: Departure clean, Stayover clean, Pickup, Deep clean (scheduled). Each type has its own checklist and expected time. Turndown: later, not in the POC.

Supervisor board: Pending → Assigned → Cleaning → Inspecting → Ready. Side states: Paused, Rework, Blocked (maintenance), DND / Refused.

Readiness rules (per hotel, versioned, code only). Default set (Proposal):
- R1 Cleaning task finished and every must-do checklist item ticked
- R2 Required photos uploaded
- R3 Inspection passed, or skipped by a hotel rule (e.g. trusted staff, sample checks)
- R4 No open repair that blocks the room
- R5 Room not out of order / out of service
- R6 Restock items ticked (linen, amenities)

Result: Ready / Not ready + the list of failed rules. On Ready, the status goes back to the PMS as Clean or Inspected (hotel setting).

## 5. The 12 agents
Only 3 agents need AI for their main job: Inspection (#3), Damage Reporting and Triage (#5), Lost and Found (#11). The other 9 are normal code, some with optional AI text. This keeps cost low.

Rules for every agent:
- Only the Orchestrator starts an agent. Agents never call each other.
- One input, one output: a result, or an error with a reason.
- When other work must follow, the agent returns an event (e.g. repair_requested, inspection_failed, repair_done, linen_delivered, room_ready). The Orchestrator decides what runs next.
- An agent changes only its own data. Only Room Readiness (#4) can mark a room "ready".
- Every run is logged: input (personal data masked), output, time, AI model, tokens, cost.
- The same event arriving twice never causes double work.
- If AI confidence is below the hotel's threshold, the answer is "Needs review" for a person, never a guess.

Main flow: PMS checkout → #2 Priority → #1 Assignment → cleaner works → #3 Inspection → (fail: rework task through #1) or (pass) → #4 Readiness → PMS and all screens updated.

### A. Room Operations

#1 Room Assignment — Code (rules + optimiser)
- Job: give rooms to staff by availability, workload, location, priority.
- Input: ordered room list from #2, staff on shift, current load (room credits by room type and cleaning type), floors, hotel limits.
- Output: room-to-employee list with a reason for each; rework goes back to the same cleaner when possible.
- Runs: start of shift, new checkout, absence, inspection_failed, supervisor request.
- Must never: go over the per-person limit; assign absent staff; move a room that is being cleaned without supervisor OK.

#2 Cleaning Priority — Code; optional LLM to read free-text guest notes
- Job: decide which rooms first; update when schedules change.
- Input: room states, departures, arrivals with expected time, early check-in, VIP, late checkout, DND / make-up-room flags, stayovers, Front Desk rush requests.
- Output: ordered list with a reason per room.
- Must never: hide a room with missing data (it flags it); schedule a DND or refused-service room.

#3 Room Inspection — Vision model + code
- Job: check reports and photos; find missed tasks and quality issues; send failures back; support human approval.
- Input: checklist results, notes, photos, hotel inspection rules.
- Output: Pass / Fail / Needs review + issue list (item, photo, confidence). Fail → event inspection_failed.
- Must never: give a final Pass where the hotel requires a human; pass a room with a must-do item unticked (code checks this before AI runs).

#4 Room Readiness — Code only
- Job: track cleaning, inspection, maintenance; apply the hotel's readiness rules.
- Input: cleaning task, inspection result, open repairs, room flags, hotel rule set.
- Output: Ready / Not ready + failed rules. Ready → event room_ready → PMS write-back + screens.
- Must never: mark ready with a mandatory check missing.

### B. Room Quality and Maintenance

#5 Damage Reporting and Triage (final name; was Room Damage Detection) — Vision model + LLM
- Job: identify reported damage; store reports and evidence; request repairs.
- Input: staff report (text, voice note turned into text, photos), room.
- Output: damage record (category, place, severity, confidence) + event repair_requested; optional "possible guest charge" draft for manager approval.
- Must never: claim damage from an unclear photo (returns Needs review); create or post a guest charge itself.

#6 Maintenance Coordination — Code; optional LLM for unclear requests
- Job: receive requests, assign the right team, track progress.
- Input: repair_requested events, teams, skills, availability.
- Output: repair task with team and status; can request a room block (out of order); on done → event repair_done.
- Must never: close a task without evidence when the hotel requires it.

### C. Inventory and Laundry

#7 Linen Inventory — Code
- Job: track sheets, towels, pillow covers etc.; find low stock; forecast needs. Owns all linen stock numbers.
- Input: counts, linen_delivered events, usage per cleaned room, linen supply requests, occupancy forecast from the PMS.
- Output: stock by item and location, par-level alerts, forecast.
- Must never: change stock without a recorded movement.

#8 Cleaning Supplies — Code
- Job: track chemicals, soaps, equipment; monitor use; alert; recommend purchase amounts.
- Input: counts, usage, staff supply requests, reorder levels.
- Output: alerts, purchase draft for approval.
- Must never: order without human approval.

#9 Laundry Management — Code
- Job: track pickup, washing, delivery (in-house or outside vendor); delays and shortages. Owns batches only.
- Input: batch updates, dirty linen collected.
- Output: batch status, delay and shortage alerts; on delivery → event linen_delivered (#7 records the stock movement).
- Must never: mark delivered without a handover record (who, count, time).

### D. Staff and Intelligence

#10 Staff Performance — Code; optional LLM summary
- Job: monitor tasks and times; understand workload; find bottlenecks; fair, explainable measures.
- Input: task times, room type, cleaning type, assignments, inspection results, pauses.
- Output: workload, bottlenecks, each measure with its formula shown.
- Must never: make job or discipline decisions; rank people without showing the formula; show individual data to anyone below supervisor.

#11 Lost and Found — Embeddings (pgvector) or LLM for matching + code
- Job: register found items; store details and photos; match guest reports; secure returns; protect privacy.
- Input: found item (details, photos, place, finder), guest loss report.
- Output: record, matches with reasons and score, return request for approval.
- Privacy: only approved roles see photos and guest data; log "ID checked by X", never store the ID image; reminder when the hotel's holding period ends.
- Must never: return an item without a person checking ID and approving.

#12 Housekeeping Analytics — Code (SQL); optional LLM text
- Job: daily, weekly, monthly reports; delays; readiness; supply use; repeated problems.
- Output: reports, charts, optional insights clearly labelled "AI summary".
- Must never: invent numbers (every figure comes from the database; AI text only uses numbers given to it).

### AI use (corrected)
- Photos → vision model: #3, #5, #11
- Voice notes → speech-to-text, then LLM: #5, staff intake
- Messy text → LLM: #5, #11; optional in #2 (guest notes) and #6 (unclear requests)
- Matching → embeddings stored in PostgreSQL (pgvector): #11
- Summaries of numbers made by code → LLM: #10, #12
- Everything else, including the staff-room match (#1) and readiness (#4), is normal code.

Staff intake (optional in POC): a cleaner types or speaks a free message ("bathroom light broken in 304"). Intake turns it into a typed request (damage, supply, lost item, other), shows it back for the cleaner to confirm, then the Orchestrator routes it.

## 6. System architecture (Proposal)
- Users: web dashboard (manager, supervisor, front desk) and phone web app / PWA (staff, maintenance). All talk only to the FastAPI backend.
- Login and roles: as in section 3; every API call checks role and hotel.
- PMS (two-way): IN — webhook receiver (or polling where a PMS has no webhooks) → one adapter per PMS → standard events. OUT — room status write-back (Clean / Inspected / Dirty / Out of order) through the same adapter, with retries. POC uses a mock PMS adapter.
- Orchestrator: receives standard events, decides which agent runs next, puts jobs on a job queue. Workers run the agents, so slow jobs (photos) never freeze the app. An event outbox makes sure no event is lost.
- PostgreSQL: all data, hotel_id on every row; pgvector extension for Lost & Found matching.
- File storage: photos in S3-compatible storage (provider to decide; POC uses local disk behind the same interface). The database keeps only a link. Photos are resized and location data is removed on upload.
- AI gateway: every AI call (vision, text, speech-to-text, embeddings) goes through it. It picks the model, sets limits per hotel, records cost, and has a fake mode for tests.
- Redis: job queue, cache, live screen updates (WebSocket or SSE).
- Notifications: live updates in the apps; optional web push to staff phones.
- Monitoring: logs, errors, timings, AI cost per hotel.
- Time and language: all times stored in UTC and shown in each hotel's time zone; all screen text in translation files.

## 7. Dashboards and applications
Items come from the brief; what each shows is a Proposal.

7.1 Hotel Manager (web)
- Total rooms: count + floor map
- Rooms waiting for cleaning: sorted by next arrival
- Rooms being cleaned: who + time so far
- Rooms under inspection: waiting time
- Ready rooms: live count
- Maintenance issues: open / late repairs, blocked rooms
- Staff workload: rooms per person vs the limit
- Inventory alerts: low stock, purchases to approve
- Daily performance reports: today's report
- Approvals inbox: purchases, guest charges, inspection overrides, lost-item returns
- AI cost this month

7.2 Housekeeping Supervisor (web, tablet)
- Assign employees: agent suggests; supervisor accepts or drags to change; reason shown; warning + reason required if over the limit
- Monitor room cleaning: live board (section 4 flow)
- Review inspections (Fail and Needs review): photos, AI issue list → Approve / Send back (rework) / Override with reason
- Manage staff workload: load per person, absent staff, one-click reassign
- Track delayed tasks: sorted by guest arrival

7.3 Front Desk (web, read-only) (Proposal)
- Room board with live status and expected ready time
- Arrivals waiting for a room
- "Rush this room" request (goes to #2)

7.4 Housekeeping Employee (phone)
- My rooms in priority order
- Cleaning checklist: must-do items marked
- Start / Pause / Finish buttons
- Upload room photos: camera opens, photo linked to a checklist item
- Report damage: item + photo + short note or voice note
- Mark DND / refused service
- Request supplies: item + quantity

7.5 Maintenance Employee (phone)
- Repair requests: room, problem, photo, urgency
- Status: Accepted → In progress → Waiting for parts → Done
- "After" photo required before Done (hotel setting)
- Request room block (out of order)

Phone app design: big buttons, little typing, many languages, works on cheap phones and weak Wi-Fi. Offline actions are queued and sent later. If two updates clash, the server keeps the latest valid one and shows the clash to the supervisor.

## 8. Privacy, security and quality targets (new)
- Guest data: only what is needed; masked in logs; never used in tests (fake data only).
- Photos: rooms only, never people; occupied-room photos only for damage or service issues; kept 90 days by default (hotel setting).
- Lost & Found: ID check is logged, ID images are never stored; unclaimed items follow the hotel's holding period.
- Staff data: used for workload and fairness, not discipline; formula always shown; check local labour and privacy law (e.g. GDPR in Europe, DPDP Act in India).
- Security: HTTPS, hashed passwords, role and hotel checks on every API, rate limits, audit log, secrets only in environment settings, OWASP Top 10 review every phase.
- Quality targets (Proposal): screens update within 5 seconds of a change; staff app usable on a low-end Android phone on a slow connection; AI photo check answers within 30 seconds; every agent run logged with its cost.

## 9. POC scope, phases and success measures (new)
POC scope: 1 demo hotel (50 rooms, 3 floors), mock PMS (two-way), all 12 agents (AI agents with real AI plus a fake mode for tests), all 5 apps, English + one more language.
Not in the POC: real PMS connection, posting guest charges to the PMS, native mobile apps, turndown service, hotel chains with many properties.

Phases:
- 0 Research and design documents (no code)
- 1 Foundation: repo, Docker, login with roles, seed data, CI, test setup
- 2 PMS (two-way mock) + Orchestrator + agents #2, #1, #4
- 3 Staff app + Supervisor board + Front Desk view
- 4 AI phase: AI gateway, #3, #5, #6, maintenance app, inspection review
- 5 Inventory and laundry: #7, #8, #9
- 6 #10, #11, #12 + complete manager dashboard
- 7 Hardening, second language, security review, demo

Success measures for the POC demo (Proposal):
- A fake checkout becomes a "Ready" room in the mock PMS with every step logged and no hand-made room list.
- No room is ever marked ready with a failed rule (automated test).
- Every "must never" rule has a passing test.
- The AI photo check agrees with a human on at least 80% of a 50-photo test set (measured and reported).
- AI cost per room per day is measured and shown.
- Every screen passes Playwright end-to-end tests on desktop and phone sizes.

## 10. Open decisions for the owner
1. Agent #5 name: "Damage Reporting and Triage" (recommended) — confirm.
2. Add the Front Desk view? (recommended)
3. First real PMS after the POC (Mews / Cloudbeds / OPERA Cloud / Apaleo / other).
4. AI provider(s) for vision, text and speech-to-text.
5. Photo storage provider.
6. Second language for the POC.
7. Default readiness rules and inspection policy (every room or a sample).
8. Guest charges: record only in the POC (recommended), post to the PMS later.
9. Where the demo will be hosted.

No code has been written and no phase has been started. Coding begins only after you approve this plan.
