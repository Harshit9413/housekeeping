# UI Spec

Every screen in plan §7, per role, with its fields and actions.
Sources: PROJECT_PLAN §3, §4, §7, §8; MASTER_PROMPT §10, §12; DECISIONS D-006; PLAN_ISSUES; ROOM_STATES.md; API_SPEC.md; research F and I.

**Read this first:**
- Plan §7 says: "Items come from the brief; **what each shows is a Proposal**." So the *list* of screens is from the plan. The exact fields, layout and wording are **Proposal — to decide (UI-P1)**.
- This file is also the product document for the Playwright **planner** (a test agent that reads it and writes test plans in `specs/`) (MASTER_PROMPT §12, research G).
- Each screen has an ID (like **M-01**). TEST_PLAN.md uses these IDs.
- Every action names the API call it uses (API_SPEC.md). All paths start with `/api/v1`.

---

## 1. Rules for every screen

### 1.1 Phone app (Staff and Maintenance)

| Rule | Source |
|---|---|
| A PWA (a web page that installs like an app and works offline). Not a native app. | plan §9, research F |
| Big buttons, little typing, many languages, cheap phones, weak Wi-Fi. | plan §7 |
| Buttons at least **48×48 dp** (dp = a size unit that looks the same on every screen). | RESEARCH_SUMMARY §1 item 12, research F (Android 48dp; WCAG 2.5.8 minimum 24×24; WCAG 2.5.5 44×44) |
| Text contrast at least 4.5:1. | research F (WCAG) |
| **Proposal — to decide (research F):** main action full width; one main action per screen; icon buttons always have a text label; icons always shown with words. | research F |
| Works on a low-end Android phone on a slow connection. Which phone: **not decided (M9)**. | plan §8, RESEARCH_SUMMARY M9 |
| No chart libraries in the phone app. Photos are made smaller on the phone before upload. | research F |
| Tailwind 4 needs Chrome 111 or newer. | research F |
| App updates: **"prompt for update"** mode, so the page never reloads in the middle of a checklist. **Proposal — to decide (research F).** | research F |

### 1.2 Offline queue (outbox)

Plan §7: "Offline actions are queued and sent later. If two updates clash, the server keeps the latest valid one and shows the clash to the supervisor."

How (**Proposal — to decide, research F §3**):
1. Every phone action is first saved in a **Dexie outbox** (Dexie = a small library for the phone's built-in database, IndexedDB). It gets a `client_action_id` (UUID). The server ignores a repeat.
2. The phone sends the outbox when the app opens, when it comes to the front, when the network comes back, and on a timer.
   Background Sync is **not** used (it does not work on iOS or Firefox).
3. Each action carries `seen_version` (the room version the phone saw) and `action_time`.
4. **Clash rule:** see **ROOM_STATES.md §7** (O5 — accepted). This file does not repeat it.
5. The phone shows a badge: **"Not sent yet (N)"**.
6. Photos taken offline wait in the outbox as **"photos pending"**. Inspection waits until they arrive. **Proposal — to decide (research F).**
7. Every clash is shown to the supervisor (screen S-02, clash list).

### 1.3 Live updates

- Web screens (board, manager dashboard, front desk) listen to **SSE** at `/api/v1/events/stream` (API_SPEC.md §6). SSE is a **Proposal — to decide (API-P10)**: plan §6 says "WebSocket or SSE".
- The message only says *what changed*. The screen then **re-reads** that data.
- Target: a change shows on screen **within 5 seconds** (plan §8).
- If the stream drops, the screen shows "Reconnecting…" and re-reads everything when back. **Proposal — to decide (UI-P2).**

### 1.4 Languages (i18n)

| Rule | Source |
|---|---|
| English + **one more** language. | plan §9 |
| Which language: **open** (M10, plan §10 decision 6). Hindi is a **Proposal — to decide**; the owner must confirm. | RESEARCH_SUMMARY M10, research F |
| All words come from i18next files (i18next 27.2.11, react-i18next 18.0.3). No text written straight into the code. | TECH_STACK.md, research F |
| Times shown in the hotel's time zone. | plan §6 |
| Second language is built in Phase 7. | MASTER_PROMPT §10 |

### 1.5 Camera

- Every camera screen shows: **"Rooms only, never people."** (plan §8; enforcement is **PI-11 — Proposal — to decide**).
- Occupied-room photos only for damage or service issues (plan §8).
- PI-11 also proposes: the vision check flags a photo that shows a person; it is deleted, not stored.

### 1.6 Web screens (Manager, Supervisor, Front Desk, Admin)

- Desktop first. Supervisor also on a tablet (plan §7.2).
- Every screen passes Playwright at desktop **and** phone size (plan §9).
- Every number that comes from a formula shows the formula (plan §8, §5 #10).
- AI text is always labelled as AI (MASTER_PROMPT §10 P6).

---

## 2. Login screens (all roles)

| ID | Screen | Fields | Actions | API |
|---|---|---|---|---|
| L-01 | Web login | Email, password | Log in | POST /auth/login |
| L-02 | Phone login | List of names (pick yours), PIN pad (big keys) | Log in | GET /auth/pin-users, POST /auth/pin-login |

- After 5 wrong PINs: "Locked for 5 minutes. Ask your supervisor." Counted per staff member and per device (research I; PERMISSIONS.md PM-P4 — **Proposal — to decide**).
- After login each role sees **only its own screens** (MASTER_PROMPT §10 P1 proof).

---

## 3. Manager (web) — plan §7.1

One dashboard page with these panels. Each panel is a screen ID.

| ID | Panel | Fields shown | Actions | API |
|---|---|---|---|---|
| M-01 | Total rooms | Count; **floor map** (each room coloured by state) | Click a room → room detail | GET /rooms, /board/floor-map |
| M-02 | Waiting for cleaning | Room, next arrival time; **sorted by next arrival** | Open room | GET /board |
| M-03 | Being cleaned | Room, **who**, **time so far** | Open room | GET /board |
| M-04 | Under inspection | Room, **waiting time** | Open review (S-03) | GET /board |
| M-05 | Ready rooms | **Live count** | — | GET /board + SSE |
| M-06 | Maintenance | **Open / late** repairs; **blocked** rooms | Open repair | GET /repairs |
| M-07 | Staff workload | Rooms per person **vs the limit** | Open S-04 | GET /workload |
| M-08 | Inventory alerts | **Low stock**; **purchases to approve** | Open approvals | GET /supplies/stock, /linen/alerts, /purchase-drafts |
| M-09 | Daily report | **Today's report**; formulas shown | — | GET /analytics/daily-report, /analytics/measures |
| M-10 | Approvals inbox | Type, what, who asked, when, why. Types: purchases, guest charges, inspection overrides, lost-item returns, + repair closed without proof (**PI-08 — Proposal — to decide**) | Approve / Reject (reason) | GET /approvals, POST approve/reject |
| M-11 | AI cost | **AI cost this month**; AI cost per room per day (plan §9) | — | GET /analytics/ai-cost |

Rules:
- Approve is disabled when the manager is the person who asked (two-person rule, research C).
- Only one manager: the Owner/Admin is the second person; if there is none, the action waits (**PI-20 — open**).
- Inspection overrides are listed to **review after**, not to approve first (**PI-07 — Proposal — to decide**).
- Guest charges are recorded only, not posted to the PMS (plan §9; plan §10 decision 8 open).
- AI summary text is labelled "AI summary" (MASTER_PROMPT §10 P6).

---

## 4. Supervisor (web, tablet) — plan §7.2

| ID | Screen | Fields shown | Actions | API |
|---|---|---|---|---|
| S-01 | Assign employees | Room list; agent's suggested cleaner; **reason shown**; each cleaner's load vs limit | **Accept**; **drag** a room to another cleaner; over the limit → **warning + reason required** | GET /tasks/{id}/assign-suggestion, POST /tasks/{id}/assign |
| S-02 | Live board | Columns: Pending → Assigned → Cleaning → Inspecting → Ready; side states Paused, Rework, Blocked, DND/Refused (plan §4). Card: room, cleaner, cleaning type, flags (VIP, Late checkout, Early arrival…), failed readiness rules. **Clash list** (from §1.2). **PMS write-back failures.** | Open card; retry a failed write-back (**API-P5 — Proposal — to decide**) | GET /board + SSE |
| S-03 | Review inspections | List of **Fail** and **Needs review**. Detail: photos, **AI issue list**, code rules that fired (X6) | **Approve** / **Send back** (rework) / **Override with reason**; add an inspection photo (**API-P9 — Proposal — to decide**) | /inspections/… |
| S-04 | Staff workload | **Load per person**, **absent staff** | **One-click reassign** of an absent person's rooms | GET /workload, POST /workload/reassign-absent |
| S-05 | Delayed tasks | Room, step, how late, guest arrival; **sorted by guest arrival** | Open card; rush | GET /tasks/delayed |
| S-06 | PIN reset (**Proposal — to decide**: not in plan §7.2; research I) | Staff name | Reset PIN | POST /auth/pin-reset |

Rules:
- Drag-to-reassign must work with a keyboard and a touch screen too (accessibility basics). **Proposal — to decide (UI-P3).**
- "Needs review" = AI score below the threshold **or** a code rule fired (X6 — accepted).
- Supervisor cannot buy or charge guests (plan §3).

---

## 5. Front Desk (web) — plan §7.3

Plan: "read-only (Proposal)". PI-06 proposes "**view + rush request only**". Whether this view exists at all is plan §10 decision 2 (open).

| ID | Screen | Fields shown | Actions | API |
|---|---|---|---|---|
| F-01 | Room board | Every room: **live status**, **expected ready time** | — | GET /rooms + SSE |
| F-02 | Arrivals waiting | Arrivals with no ready room yet | — | GET /rooms?arrival=today |
| F-03 | Rush this room | Room, short reason | **Rush** → goes to #2 Priority | POST /rooms/{id}/rush |

Front Desk never sees a status-change button and never sees staff performance (plan §3).

---

## 6. Housekeeping employee (phone) — plan §7.4

| ID | Screen | Fields shown | Actions | API |
|---|---|---|---|---|
| E-01 | My rooms | My rooms **in priority order**: room number, cleaning type, flags, arrival time. "Not sent yet (N)" badge. | Open room | GET /tasks/mine |
| E-02 | Room / checklist | Checklist for this cleaning type; **must-do items marked**; restock section (R6, **PI-17 — Proposal — to decide**) | Tick item; **Start / Pause / Finish** (one big button that changes) | /tasks/{id}/… |
| E-03 | Camera | Live camera; reminder "**Rooms only, never people**" | Take photo → **linked to a checklist item** | POST /tasks/{id}/photos |
| E-04 | Report damage | **Item** (pick from list), **photo**, **short note or voice note** | Send | POST /damage-reports |
| E-05 | DND / Refused | Two big buttons | **Mark DND**; **Mark refused service** | POST /rooms/{id}/flags |
| E-06 | Request supplies | **Item** (pick from list), **quantity** (+/− buttons) | Send | POST /supply-requests |
| E-07 | Found item | Photo, room, note | Send | POST /lost-items |

Rules:
- **Finish** is refused while a must-do item is open (R1, plan §4).
- Pause asks for a reason (pick from a list, little typing). **Proposal — to decide (UI-P4).**
- Staff see their own tasks and times only, **no performance measures** (PI-09 — Proposal — to decide).
- E-07 comes from plan §3 ("lost-item reports"), not from the §7.4 list.
- Voice note: speech-to-text provider is open (PI-12, plan §10 decision 4). Browser speech recognition is **not** used (it sends audio to Google or Apple — RESEARCH_SUMMARY §2 item 5).
- Optional **staff intake**: type or speak a message → shown back as a typed request → cleaner taps **Confirm** (plan §5, MASTER_PROMPT §10 P4). API: POST /intake, POST /intake/{id}/confirm (**API-P11 — Proposal — to decide**).

---

## 7. Maintenance employee (phone) — plan §7.5

| ID | Screen | Fields shown | Actions | API |
|---|---|---|---|---|
| T-01 | Repair requests | **Room**, **problem**, **photo**, **urgency** | Open repair | GET /repairs/mine |
| T-02 | Repair detail | Status: **Accepted → In progress → Waiting for parts → Done** | Move to next status; add before/after photo | PATCH /repairs/{id}/status, POST /repairs/{id}/photos |
| T-03 | After photo | Camera with "Rooms only, never people" | Take photo. **Done is locked until the after-photo is taken** when the hotel setting asks for it. | POST /repairs/{id}/photos |
| T-04 | Request room block | Room, reason, expected end time (B-Q3) | Request block, with a reason. Out of order or Out of service by reason (**PI-22 — open**) | POST /rooms/{id}/block-request |
| T-05 | Close without proof | Reason | Ask a manager (goes to approvals) | POST /repairs/{id}/close-without-proof |

Maintenance never sees cleaning-status buttons (plan §3).
T-05 follows plan §1 rule 2; who approves is **PI-08 — Proposal — to decide**.

---

## 8. Admin and other web screens (not in plan §7)

Plan §7 has 5 apps and no admin screens. These screens are needed for setup (plan §3: Admin = "setup only") and for Phases 5–6. All are **Proposal — to decide (UI-P5)**.

| ID | Screen | Who | API |
|---|---|---|---|
| A-01 | Hotels (name, time zone) | Admin | /admin/hotels |
| A-02 | Users and roles | Admin | /admin/users |
| A-03 | Rooms, floors, room types | Admin | /admin/rooms |
| A-04 | Readiness rules R1–R6 | Admin, Manager (who does what: PERMISSIONS.md PM-P5) | /admin/readiness-rules |
| A-05 | Checklists per cleaning type | Admin, Manager | /admin/checklists |
| A-06 | Hotel settings (after-photo needed, inspection skip, photo keep days — default 90, plan §8) | Admin, Manager | /admin/settings |
| X-01 | Lost and found (items, holding-period reminder, matches, return request with "ID checked" tick — **no ID photo**) | Manager, Front Desk (Front Desk part: **PI-19 — open**). Supervisor and Staff log found items through E-07 (PERMISSIONS.md row 9). | /lost-items, /loss-reports |
| X-02 | Laundry batches and handover | Manager, Supervisor | /laundry/batches |
| X-03 | Linen and supplies stock | Manager, Supervisor | /linen/stock, /supplies/stock |

---

## 9. Open points (all "Proposal — to decide")

| ID | What |
|---|---|
| UI-P1 | Exact fields, layout and wording of every screen |
| UI-P2 | "Reconnecting…" behaviour of the live board |
| UI-P3 | Keyboard/touch alternative to drag |
| UI-P4 | Pause reason list |
| UI-P5 | Admin and extra screens (§8) |
| M9 | Reference phone |
| M10 / plan §10 decision 6 | Second language (Hindi proposed) |
| Plan §10 decision 2 | Front Desk view |
| PI-06, PI-07, PI-08, PI-09, PI-11, PI-12, PI-17, PI-19, PI-20, PI-22 | See PLAN_ISSUES.md |
| PM-P4, PM-P5 | PIN lock count; Manager vs Admin over Ready rules (PERMISSIONS.md) |
| API-P9, API-P10, API-P11 | Inspection photo upload; SSE vs WebSocket; AI route paths (API_SPEC.md) |
| S-06 | PIN reset screen (not in plan §7) |
| research F | Offline photos "pending"; prompt-for-update; button rules in §1.1 |
