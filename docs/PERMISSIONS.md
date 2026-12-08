# Permissions

Date: 2026-12-07. Written in easy words.

**Sources:** docs/PROJECT_PLAN.md §1, §3 (roles), §5 (agent rules), §7.1–7.3 (screens); docs/PLAN_ISSUES.md (PI-06, PI-07, PI-08, PI-09, PI-19, PI-20); docs/DECISIONS.md (D-006); research I (security and privacy); research D (backend); research F (SSE); docs/DATA_MODEL.md §6 (RLS); docs/AGENT_CONTRACTS.md §4 (two-person rule).

Words used: *role* = the job type a login has. *RLS* (row-level security) = the database itself hides rows from other hotels. *Argon2id* = a slow, safe way to store passwords and PINs so they cannot be read back. *SSE* = one-way live messages from the server to the browser. *Audit log* = the list of who did what and when.

---

## 1. The 6 roles (plan §3)

| Role | What they do |
|---|---|
| **Manager** | Sees and runs everything in their own hotel. Approvals, settings, reports. |
| **Supervisor** | Assigns and reassigns, reviews inspections, rework, workload. Cannot approve purchases or guest charges. |
| **Front Desk** | Sees the room board. Can ask to rush a room. Cannot change any status. Cannot see performance. |
| **Staff** (cleaner) | Own rooms, checklists, photos, damage / supply / found-item reports. Cannot see other people's data. |
| **Maintenance** | Own repairs, repair status, photos, block request. Cannot change cleaning status. |
| **Admin** | Setup only: hotels, users, rules. |

Every login belongs to **one hotel**. A person never sees another hotel's data. Whether an admin is per hotel or works across hotels is **Proposal — to decide DM-P9** (docs/DATA_MODEL.md).

---

## 2. Role × action matrix

Key: **Yes** = allowed. **No** = blocked. **Own** = only their own tasks / data. **Proposal (ID)** = not decided yet.

| # | Action | Manager | Supervisor | Front Desk | Staff | Maintenance | Admin |
|---|---|---|---|---|---|---|---|
| 1 | View the room board (live) | Yes | Yes | Yes | No (own list only) | No (own list only) | No |
| 2 | Send a rush request (`rush_requested`) | Yes | Yes | **Yes** (PI-06) | No | No | No |
| 3 | Change a room status by hand | No | No | No | No | No | No |
| 4 | Mark a room Ready | No — only agent #4 | No — only agent #4 | No | No | No | No |
| 5 | Assign / reassign rooms | Yes | Yes | No | No | No | No |
| 6 | Move a room that is being cleaned | Yes | Yes (this is the "supervisor OK" in #1) | No | No | No | No |
| 7 | See and work own tasks (start, pause, done) | — | — | No | Own | Own (repairs) | No |
| 8 | Tick checklist, upload photos | — | Yes (inspection) | No | Own | Own (repair photos) | No |
| 9 | Report damage / supply need / found item | Yes | Yes | No (found item: see PI-19) | Yes | Yes (damage) | No |
| 10 | Report a guest's lost item (`loss_reported`) | Yes | No | Yes (PI-19, open) | No | No | No |
| 11 | See workload of all staff | Yes | Yes | No | No | No | No |
| 12 | See performance measures (#10) | Yes | Yes | No | **No** (PI-09) | No | No |
| 13 | See own task list and times | — | — | — | Yes (PI-09) | Yes | — |
| 14 | Review an inspection (Needs review → Pass / Fail) | Yes | Yes | No | No | No | No |
| 15 | Override an inspection result (with a reason) | Yes | Yes — see §3 (PI-07) | No | No | No | No |
| 16 | Approve a guest charge | Yes | **No** | No | No | No | No |
| 17 | Approve a lost-item return (after ID check) | Yes | No | No | No | No | No |
| 18 | Approve a purchase draft | Yes | **No** | No | No | No | No |
| 19 | Close a repair without evidence | Approves (PI-08) | No | No | No | Asks only | No |
| 20 | Update repair status, ask to block a room | Yes | No | No | No | Yes | No |
| 21 | Change cleaning status | No (only through tasks and agents) | No | No | Own task | **No** | No |
| 22 | Hotel settings (Ready rules, AI threshold, evidence rule) | Yes (see PM-P5) | No | No | No | No | Yes |
| 23 | Create users, hotels, rule sets | No (see PM-P5) | No | No | No | No | Yes |
| 24 | Reset a staff PIN | Yes | **Yes** | No | No | No | Yes |
| 25 | Reports and analytics (#12) | Yes | Yes (Proposal — to decide PM-P1) | No | No | No | No |
| 26 | Read the audit log | Yes | No | No | No | No | Yes (Proposal — to decide PM-P2) |
| 27 | View a photo | Yes | Yes | No | Own | Own | No |

Notes:
- Row 3 and 4: **nobody** sets a status by hand. Statuses change only through tasks, events and agents. Only #4 sets Ready (plan §1 rule 3).
- Row 2: Front Desk is "**view + rush request only**". It can never change a status (PI-06, Proposal — to decide).
- Rows 9, 10 and §3: **PI-19 (open)** proposes that Front Desk can also create a found-item record and ask for a return; a Manager approves the return. This is wider than "view + rush only" (PI-06). The owner decides in PI-19; this file does not decide it.
- Rows 22 and 23: plan §3 gives the Manager "settings" and the Admin "rules". It does not say who changes a hotel's Ready rules. **Proposal — to decide PM-P5:** the Admin creates the rule set at setup (row 23); the Manager changes the values for their own hotel (row 22). The default rules themselves are plan §10 decision 7 (open).
- Row 12–13: in the POC, staff see only their own task list and times, not performance measures (PI-09, Proposal — to decide). They never see other people's data (plan §3).
- Rows marked "—" do not apply to that role's screen in the plan.
- Rows 10, 25, 26: the plan does not name every role for these. Row 10 follows docs/EVENTS.md ("Front Desk or Manager"). Rows 25 and 26 are proposals (PM-P1, PM-P2).

---

## 3. Who approves what

All approvals go through the `approvals` table. **The approver can never be the person who asked** (`CHECK (decided_by <> requested_by)`; docs/AGENT_CONTRACTS.md §4).

| Approval | Who asks | Who approves | Source |
|---|---|---|---|
| Guest charge (draft from #5) | agent #5 / supervisor | Manager. In the POC the charge is only **recorded**, never posted to the PMS (plan §9 "Not in the POC"; plan §10 decision 8 is open). #5 never creates or posts a charge itself (plan §5 #5). | plan §1 rule 2, §5 #5, §7.1 |
| Lost-item return | Front Desk (PI-19, open) / Manager | Manager, after "ID checked by X" is logged | plan §5 #11, §7.1, PI-19 |
| Purchase order (draft from #8) | agent #8 / supervisor | Manager | plan §5 #8, §7.1 |
| **Inspection override** | Supervisor (with a reason) | **Proposal — to decide PI-07:** the override works at once and is logged; the manager reviews it afterwards in the inbox. The reviewer must be a different person. Other option: the manager approves before it takes effect. | plan §7.1, §7.2 |
| **Close a repair without evidence** (when the hotel requires evidence) | Maintenance | **Proposal — to decide PI-08:** Manager, in the approvals inbox. | plan §1 rule 2, §5 #6 |

**Only one manager (PI-20, open):** the seed has 1 manager per hotel (DATA_MODEL.md). Then a manager's own request (for example a return the manager asked for) cannot be approved by a different manager. PI-20 proposes: the Owner/Admin is the second person; if there is no second person, the action waits. This file does not decide it.

---

## 4. Login

### 4.1 Web (Manager, Supervisor, Front Desk, Admin)

- Email + password.
- Session in a **secure cookie** (HttpOnly, Secure, SameSite). A cookie is needed because the live board uses SSE, and the browser's SSE tool cannot send a login header (research F, I; MDN EventSource).

### 4.2 Phones (Staff, Maintenance)

- **Name picker + PIN.** The person taps their name, then types their PIN.
- The name list shows only people of the hotel the phone belongs to. How a phone is tied to a hotel is **Proposal — to decide PM-P3**.

### 4.3 How passwords and PINs are stored

- **Argon2id**, at least **19 MiB memory, 2 iterations, parallelism 1** (OWASP Password Storage cheat sheet, research I).
- Never stored or logged in plain text. PINs for seed data are printed once and never committed (docs/DATA_MODEL.md §7).

### 4.4 PIN lockout and reset

- **5 wrong PINs in a row → the PIN is locked for 5 minutes.** Wrong tries are counted per staff member and per device (same as API_SPEC.md §2.2). (**Proposal — to decide PM-P4**; research I proposal. A short PIN is easy to guess without a lock.)
- Every wrong try and every lock is written to `audit_log` (user, time, device; never the PIN typed).
- A **supervisor** (or manager / admin) can reset a PIN. The reset is logged in `audit_log` with who did it.

---

## 5. How the rules are enforced (two walls)

1. **App wall.** One FastAPI dependency (a shared check that runs before each route) checks the user's **role and hotel** on every route. A test lists all routes and **fails if any route has no check** (research I). Test: `test_every_route_has_permission_check`.
2. **Database wall.** RLS on every table with `hotel_id` (docs/DATA_MODEL.md §6). The app logs in as `hk_app`, not the table owner. Each transaction runs `SET LOCAL app.hotel_id`.
3. **Other hotel's IDs.** Asking for a room, task or photo of another hotel answers **404** (as if it does not exist), so other hotels' IDs are not revealed (research I). Test: `test_cross_hotel_id_returns_404` (seed has 2 hotels, X3).
4. **Photos** are never public links. They are served by an endpoint that checks role and hotel. Kept 90 days (research I).
5. **Agents** act as a system user (`agent:#N` in the `_by` columns). Each agent may write only its own tables (docs/AGENT_CONTRACTS.md §1 rule 4). They also run inside `SET LOCAL app.hotel_id`.
6. **Staff privacy:** no GPS tracking, performance formulas are shown, no automatic punishment (research I, P15).

Tests for the matrix: one test per "No" cell in the main rows (for example `test_front_desk_cannot_change_status`, `test_supervisor_cannot_approve_charge`, `test_staff_cannot_see_other_staff`, `test_maintenance_cannot_change_cleaning_status`, `test_front_desk_cannot_see_performance`).

---

## 6. Open points in this file

| ID | What | Status |
|---|---|---|
| PI-06 | Front Desk = view + rush request only | Proposal — to decide |
| PI-07 | Inspection override: act now, manager reviews after | Proposal — to decide |
| PI-08 | Manager approves closing a repair without evidence | Proposal — to decide |
| PI-09 | Staff see own tasks and times, not performance | Proposal — to decide |
| DM-P9 | Admin per hotel or across hotels | Proposal — to decide |
| PM-P1 | Supervisor can see reports | Proposal — to decide |
| PM-P2 | Admin can read the audit log | Proposal — to decide |
| PM-P3 | How a phone is tied to one hotel | Proposal — to decide |
| PM-P4 | PIN lockout: 5 wrong tries → 5 minutes, counted per staff member and per device | Proposal — to decide |
| PM-P5 | Who changes a hotel's Ready rules: Admin creates, Manager changes values (rows 22–23) | Proposal — to decide |
| PI-19 | Front Desk can create a found-item record and ask for a return | Open (owner) |
| PI-20 | Two-person rule when a hotel has only 1 manager | Open (owner) |
