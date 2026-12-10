# API Spec

How the screens and the PMS talk to our server.
Sources: PROJECT_PLAN §3–§9, MASTER_PROMPT §9 and §14, DECISIONS D-006, PLAN_ISSUES, ROOM_STATES.md, EVENTS.md, research D, F, G and I.

**Read this first:**
- The plan does **not** list endpoint paths (web addresses for each action). Every path below is **our own proposal**. The whole list is **Proposal — to decide (API-P1)**.
- What each endpoint must *do* comes from the plan or an accepted decision. Its source is shown in the table.
- Role short names: **M** = Manager, **S** = Supervisor, **FD** = Front Desk, **St** = Staff (cleaner), **Mt** = Maintenance, **A** = Admin (plan §3).
- "Own" means "the person's own records only" (plan §3: staff "cannot see other people's data").

---

## 1. Basics

| Topic | Rule | Source |
|---|---|---|
| Style | REST (plain web addresses + GET/POST/PATCH) with JSON. | MASTER_PROMPT §9 |
| Prefix | Every path starts with `/api/v1`. | Owner's request for this doc |
| Server | FastAPI 0.165.2, Pydantic 2.14.4 checks every input and output. | research D, TECH_STACK.md |
| Times | Stored in UTC. Sent as ISO 8601 with a time zone. The screen shows the hotel's own time zone. | plan §6 |
| IDs | Every write from a phone carries a `client_action_id` (a UUID, a random unique ID made on the phone). The server ignores a repeat. | research F §3 |
| Photos | Sent as files (multipart upload). Stored on disk behind an S3-style interface. The database keeps only the link. | plan §6, MASTER_PROMPT §14 |
| Photo clean-up | The server removes location data (EXIF) by **re-saving** the image, not by `exif_transpose` alone. | research I |
| Logs | No secrets, guest IDs or full personal data in logs. | MASTER_PROMPT §14 |

### 1.1 One error format

Every error has the same shape:

```json
{
  "code": "ROOM_NOT_FOUND",
  "message": "This room does not exist.",
  "details": {"room_id": "…"},
  "request_id": "…"
}
```

- `code` — a fixed word that code can check.
- `message` — easy words for a person.
- `details` — extra facts (can be empty).
- `request_id` — a unique ID for this call. The same ID is in our logs, so a problem can be traced (plan §1 rule 4).
  Every response also carries it in the `X-Request-ID` header, and every JSON log line for that call has the same `request_id` (P1-T08). The header name is **Proposal — to decide**.

Status codes used (**Proposal — to decide (API-P2)**):

| Code | When |
|---|---|
| 400 | Bad input (failed Pydantic check) |
| 401 | Not logged in, or bad webhook signature (research D §5) |
| 403 | Logged in, but this role may not do this |
| 404 | Not found — **also used for another hotel's record**, so a caller cannot learn that it exists (research I, OWASP API1) |
| 409 | Clash: the room changed since the phone saw it (ROOM_STATES.md §7) |
| 422 | Not allowed by a rule (for example a readiness rule failed) |
| 423 | PIN locked (see §2.2) |
| 429 | Too many calls (rate limit, plan §8) |

---

## 2. Login (auth)

### 2.1 Two ways in (plan §3)

| Who | How | Source |
|---|---|---|
| Web (Manager, Supervisor, Front Desk, Admin) | Email + password | plan §3 |
| Phones (Staff, Maintenance) | Pick your name from a list, then type a PIN | plan §3 |

Both end with a **cookie session** (a small login ticket the browser keeps):
- `HttpOnly` (page scripts cannot read it) and `SameSite` (other sites cannot send it). Sessions expire. (research I, OWASP A07)
- Live updates (SSE) also use this cookie, because the browser's `EventSource` cannot send a login header. (research F, MDN)
- Passwords and PINs are stored with **Argon2id** (a slow, safe scramble). (research I)

### 2.2 PIN lock — Proposal — to decide (research I)

- 5 wrong PINs → locked for 5 minutes. Counted per staff member **and** per device.
- Every failed try is written to `audit_log`.
- A supervisor, manager or admin can reset a PIN (PERMISSIONS.md row 24).

### 2.3 Hotel check on every call

Two walls, both always on:

1. **App check.** One FastAPI dependency (shared check code) runs on every route. It reads the session, finds the user's hotel and role, and refuses wrong roles. A test fails if any route does not use it. (research I — keeping this app check next to RLS is a Proposal — to decide (API-P8))
2. **Database check (RLS).** Row-level security (the database hides other hotels' rows) is ENABLED and FORCED on every hotel table. FastAPI logs in as `hk_app` (not the table owner, not superuser, no BYPASSRLS). Each request runs `SET LOCAL app.hotel_id = …`. Background jobs set it too. (research D, I; RESEARCH_SUMMARY §1 item 7)

Another hotel's record → **404** (same as PERMISSIONS.md §5; **Proposal — to decide (API-P2)**). Never its data. (OWASP API1 BOLA = seeing another record by changing its ID; research I)

---

## 3. Endpoint tables

All paths start with `/api/v1`. ✓ = allowed. "Own" = own records only. Blank = refused (403).

### 3.1 Auth

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| POST | /auth/login | Email + password → cookie | ✓ | ✓ | ✓ | | | ✓ | plan §3 |
| GET | /auth/pin-users?device=… | Name list for the PIN screen | | | | ✓ | ✓ | | plan §3 |
| POST | /auth/pin-login | Name + PIN → cookie; lock after 5 tries | | | | ✓ | ✓ | | plan §3, research I |
| POST | /auth/logout | End the session | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | research I |
| GET | /auth/me | Who am I, my hotel, my role, my language | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | MASTER_PROMPT §10 P1 ("sees only its own screens") |
| POST | /auth/pin-reset | Reset a staff PIN (the plan does not name a PIN reset; in the POC for Manager, Supervisor, Admin — **PI-25, D-007**) | ✓ | ✓ | | | | ✓ | research I, PERMISSIONS.md row 24 |

- `GET /auth/pin-users` also takes `hotel=<id>`, so the phone shows only its own hotel's names (PM-P3; **Proposal — to decide**, D-010). A PIN is 4–6 digits (research I). Session cookie `hk_session`, 12 hours (D-010).

### 3.2 Rooms and board

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /rooms | All rooms: occupancy, condition, flags, board step, expected ready time | ✓ | ✓ | ✓ | | | | plan §4, §7.1, §7.3 |
| GET | /rooms/{id} | One room + history (who, when, why) | ✓ | ✓ | ✓ | | | | plan §1 rule 4 |
| GET | /board | Live board cards (Pending → Ready + side states) | ✓ | ✓ | ✓ | | | | plan §4, §7.2 |
| GET | /board/floor-map | Floor map of all rooms | ✓ | ✓ | | | | | plan §7.1 |
| GET | /rooms/{id}/readiness | R1–R6 result for this room, with the failed rules | ✓ | ✓ | ✓ | | | | plan §4 |
| POST | /rooms/{id}/rush | "Rush this room" → event `rush_requested` → #2 Priority | ✓ | ✓ | ✓ | | | | plan §7.3, PI-06 |
| POST | /rooms/{id}/flags | Set or clear DND / Refused / Make up room | ✓ | ✓ | | Own | | | plan §4, §7.4 |

Rules:
- **No endpoint sets a room to Ready.** Only agent #4 does that, inside the server (MASTER_PROMPT §14, plan §1 rule 3).
- Front Desk can **never** change a room status. "View + rush request only" (PI-06 — Proposal — to decide).
- Stayover rooms end as "Serviced", not Ready (PI-03 — Proposal — to decide).

### 3.3 Tasks (cleaning)

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /tasks/mine | My rooms in priority order | | | | Own | | | plan §7.4 |
| GET | /tasks | All tasks (filter by step, floor, staff) | ✓ | ✓ | | | | | plan §7.2 |
| GET | /tasks/{id} | One task + its checklist | ✓ | ✓ | | Own | | | plan §7.4 |
| POST | /tasks/{id}/start | Start → `cleaning_started` | | | | Own | | | plan §7.4, EVENTS.md |
| POST | /tasks/{id}/pause | Pause (with reason) → `cleaning_paused` | | | | Own | | | plan §7.4 |
| POST | /tasks/{id}/finish | Finish → `cleaning_done`. Refused if a must-do item is open (R1). | | | | Own | | | plan §4 R1, §7.4 |
| PATCH | /tasks/{id}/checklist/{item_id} | Tick an item | | | | Own | | | plan §7.4 |
| POST | /tasks/{id}/photos | Add a photo, linked to a checklist item | | | | Own | | | plan §7.4 |
| POST | /tasks/{id}/assign | Accept the suggestion, or drag to another cleaner. Over the limit → needs a `reason`. | ✓ | ✓ | | | | | plan §7.2, §5 #1 |
| GET | /tasks/{id}/assign-suggestion | #1's suggestion with its reason | ✓ | ✓ | | | | | plan §5 #1, §7.2 |
| GET | /tasks/delayed | Delayed tasks, sorted by arrival time | ✓ | ✓ | | | | | plan §7.2 |
| GET | /workload | Each cleaner's credits vs limit; absent staff | ✓ | ✓ | | | | | plan §7.1, §7.2 |
| POST | /workload/reassign-absent | One-click: move an absent cleaner's rooms | ✓ | ✓ | | | | | plan §7.2 |

Every phone write here carries `client_action_id`, `action_time` (phone clock) and `seen_version` (the room version the phone saw). A wrong version → **409** clash, handled by the one clash rule in **ROOM_STATES.md §7** (O5 — accepted).

### 3.4 Inspections

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /inspections?result=fail,needs_review | Review list | ✓ | ✓ | | | | | plan §7.2 |
| GET | /inspections/{id} | Photos + AI issue list + rules that fired | ✓ | ✓ | | | | | plan §7.2, X6 |
| POST | /inspections/{id}/approve | Approve | ✓ | ✓ | | | | | plan §7.2 |
| POST | /inspections/{id}/send-back | Send back → rework task | ✓ | ✓ | | | | | plan §7.2 |
| POST | /inspections/{id}/override | Override, **reason required**. Takes effect now; manager reviews later (PI-07 — Proposal — to decide). | ✓ | ✓ | | | | | plan §7.2, PI-07 |
| POST | /inspections/{id}/photos | Supervisor adds an inspection photo (**Proposal — to decide (API-P9)**) | ✓ | ✓ | | | | | PERMISSIONS.md row 8 |

- "Needs review" = AI score below the threshold **or** a fixed code rule fires (X6 — accepted).
- If the AI fails, the room stays in the **Inspecting** step and is never passed (fail closed). (research E, A10; plan §4)

### 3.5 Repairs (maintenance)

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| POST | /damage-reports | Damage report: item, photo, note or voice → #5 | ✓ | ✓ | | ✓ | ✓ | | plan §7.4, §5 #5, PERMISSIONS.md row 9 |
| GET | /repairs/mine | My repair requests | | | | | Own | | plan §7.5 |
| GET | /repairs | All repairs, open and late | ✓ | ✓ | | | | | plan §7.1 |
| PATCH | /repairs/{id}/status | Accepted → In progress → Waiting for parts → Done | ✓ | | | | Own | | plan §7.5, PERMISSIONS.md row 20 |
| POST | /repairs/{id}/photos | Before / after photo | | | | | Own | | plan §7.5 |
| POST | /repairs/{id}/close-without-proof | Asks a person to approve (goes to approvals) | | | | | Own | | plan §1 rule 2, PI-08 |
| POST | /rooms/{id}/block-request | Ask to block a room, **with a reason** → `room_blocked`. Out of order or Out of service by reason (PI-22, D-007). | ✓ | | | | Own | | plan §7.5, §5 #6, PERMISSIONS.md row 20, PI-22 |

- "Done" is refused without an after-photo **when the hotel setting asks for it** (plan §7.5).
- Maintenance can **never** change cleaning status (plan §3).

### 3.6 Linen

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /linen/stock | Linen stock by item and place | ✓ | ✓ | | | | | plan §5 #7, §7.1 |
| GET | /linen/alerts | Below par (minimum level) | ✓ | ✓ | | | | | plan §5 #7 |
| GET | /linen/forecast | Forecast (numbers from code, not AI) | ✓ | ✓ | | | | | plan §5 #7, §1 rule 1 |

Only #7 changes linen stock (MASTER_PROMPT §10 P5: "#9 batches, #7 stock").

### 3.7 Supplies

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| POST | /supply-requests | Ask for an item + quantity | ✓ | ✓ | | ✓ | | | plan §7.4, PERMISSIONS.md row 9 |
| GET | /supply-requests | List and route requests | ✓ | ✓ | | Own | | | MASTER_PROMPT §10 P5 |
| GET | /supplies/stock | Stock and par alerts | ✓ | ✓ | | | | | plan §7.1 |
| GET | /purchase-drafts | Purchase drafts (sent to approvals) | ✓ | | | | | | plan §7.1 |

Supervisor cannot buy anything (plan §3).

### 3.8 Laundry

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /laundry/batches | Laundry batches | ✓ | ✓ | | | | | plan §5 #9 |
| POST | /laundry/batches | New batch | ✓ | ✓ | | | | | plan §5 #9 |
| POST | /laundry/batches/{id}/handover | Handover record → `linen_delivered` | ✓ | ✓ | | | | | plan §5 #9, EVENTS.md |

`linen_delivered` is sent **only** with a handover record (EVENTS.md).

### 3.9 Lost and found

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| POST | /lost-items | Log a found item (photo, room, note) | ✓ | ✓ | | ✓ | | | plan §5 #11 |
| GET | /lost-items | List, with holding-period reminders | ✓ | ✓ | ✓ | | | | plan §5 #11, MASTER_PROMPT §10 P6; FD: PI-19 (D-007) |
| POST | /loss-reports | Guest says they lost something | ✓ | | ✓ | | | | plan §5 #11, PERMISSIONS.md row 10; FD: PI-19 (D-007) |
| GET | /loss-reports/{id}/matches | Possible matches (pgvector, then code score) | ✓ | | ✓ | | | | PI-13 — Proposal — to decide; FD: PI-19 (D-007) |
| POST | /lost-items/{id}/return-request | Ask to return → approvals. ID check is **logged, the ID image is never stored.** | ✓ | | ✓ | | | | plan §8, MASTER_PROMPT §14; FD: PI-19 (D-007) |

### 3.10 Approvals

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /approvals | Inbox: purchases, guest charges, inspection overrides, lost-item returns, repair closed without proof | ✓ | | | | | | plan §7.1, PI-07, PI-08 |
| POST | /approvals/{id}/approve | Approve | ✓ | | | | | | plan §1 rule 2 |
| POST | /approvals/{id}/reject | Reject, with a reason | ✓ | | | | | | plan §1 rule 2 |

- **Two-person rule:** the approver is not the requester. Same person → 403. (research C, NIST)
- **Only one manager (PI-20, D-007):** the Owner/Admin is the second person; if there is none, the action waits.
- Nothing is ever approved by itself (MASTER_PROMPT §14).
- Guest charges are only **recorded** in the POC, not posted to the PMS (plan §9 "not in the POC"; plan §10 decision 8 open). #5 never creates or posts a charge (plan §5 #5).
- Inspection overrides are **reviewed after**, not approved first (PI-07 — Proposal — to decide).

### 3.11 Analytics

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /analytics/daily-report | Daily report | ✓ | ✓ | | | | | plan §7.1 |
| GET | /analytics/measures | Staff measures, **formula shown** with every number | ✓ | ✓ | | | | | plan §5 #10, §8 |
| GET | /analytics/ai-cost | AI cost this month; AI cost per room per day | ✓ | | | | | | plan §7.1, §9 |
| GET | /analytics/summary | AI summary of numbers made by SQL, **labelled as AI** | ✓ | | | | | | MASTER_PROMPT §10 P6 |

- Numbers come from SQL only. AI never invents a number (MASTER_PROMPT §14).
- No per-person data below supervisor (plan §5 #10). Staff see only their own tasks and times, not measures (PI-09 — Proposal — to decide).

### 3.12 Admin

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| CRUD | /admin/hotels | Hotels, time zone | | | | | | ✓ | plan §3, §6 |
| CRUD | /admin/users | Users, roles, PINs | | | | | | ✓ | plan §3 |
| CRUD | /admin/rooms | Rooms, floors, room types | | | | | | ✓ | plan §3, PI-15 |
| CRUD | /admin/readiness-rules | R1–R6 settings per hotel. Admin creates the rule set; the Manager changes the values (PM-P5 / PI-26, D-007). | ✓ | | | | | ✓ | plan §4, §10 decision 7, PERMISSIONS.md rows 22–23 |
| CRUD | /admin/checklists | Checklists per cleaning type | ✓ | | | | | ✓ | MASTER_PROMPT §10 P3 |
| PATCH | /admin/settings | Hotel settings (after-photo needed, inspection skip, credit limit) | ✓ | | | | | ✓ | plan §3, §7.5 |

CRUD = create, read, update, delete.
Manager has "settings" (plan §3). Admin is "setup only" (plan §3). Who owns which setting: **Proposal — to decide (API-P3)**; PERMISSIONS.md is the final word.

### 3.13 System

| Method | Path | What it does | M | S | FD | St | Mt | A | Source |
|---|---|---|---|---|---|---|---|---|---|
| GET | /health | Says the server is up: `{"status": "ok"}`. No login, no hotel data. Also asks the database `SELECT 1`; if the database does not answer it returns 503 `{"status": "db_down"}` (P1-T04). | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | MASTER_PROMPT §10 P1 ("health check"), P1-T03. Path is part of API-P1. Open to anyone, also without login (load balancer use) — **Proposal — to decide** |

---

## 4. PMS webhooks (messages the PMS sends us)

`POST /api/v1/pms/{pms_source}/webhook`  — no user cookie; checked by signature.

Steps (research D §5, Standard Webhooks):
1. Read the **raw body**. Check the signature over the exact bytes, in constant time. Check the timestamp (Proposal — to decide: 5 minutes). Fail → **401**, logged.
2. Save into `pms_events` with `UNIQUE(hotel_id, pms_source, external_event_id)` and `ON CONFLICT DO NOTHING`. This is the **idempotency key** (the "seen this before?" key).
   - Key = the PMS's own event ID (`webhook-id`). If none, `pms + type + reservation_or_room_id + occurred_at` (EVENTS.md §2).
3. In the same database step, add an outbox row.
4. Reply **200** fast. The real work runs in the worker.
5. A repeat also gets **200**, so the PMS stops retrying.

- Each PMS signs differently. Each PMS adapter (one per PMS) says how. Apaleo: **not verified** (research D, B-Q11).
- A timed catch-up check (poll) runs too, because webhooks can be lost (RESEARCH_SUMMARY §1 item 3).
- Older news is dropped by `occurred_at` / version (B-Q5).
- The POC uses the **mock PMS** (plan §6, §9). Mock-only control endpoints (fire checkout, arrival, room move, late checkout, DND) are **Proposal — to decide (API-P4)**: `POST /api/v1/mock-pms/fire/{event}`, Admin only, switched off outside the demo.

Event names: EVENTS.md §2.

---

## 5. PMS write-back (we tell the PMS)

| Rule | Source |
|---|---|
| Write-back happens **only** from status events (`room_ready`, and condition events). Never straight from a screen. | MASTER_PROMPT §14 |
| Send **all 6 conditions** (Dirty, Pickup, Clean, Inspected, Out of order, Out of service) where the PMS supports them. Mapping table: ROOM_STATES.md §6. | X5 — accepted |
| If inspection was **skipped**, send **Clean**, never Inspected. | PI-04 — Proposal — to decide |
| Each write is put in the outbox in the same database step as the change, then sent by a worker. | EVENTS.md §5, research B §5 |
| Each call carries an `Idempotency-Key`. | EVENTS.md §5 |
| Retries: timeout → retry same key; 5xx → wait 1/2/4/8/16 s with jitter; 429 → wait retry-after; 401 → refresh login once; 400 → no retry. | research B §5 |
| After the last failure → `pms_writeback_failed`, shown to the supervisor. | EVENTS.md §3 |
| Our own change coming back from the PMS (an "echo") is ignored. No write loops. | ROOM_STATES.md §6, B-Q7 |

Supervisor screen for failed writes: `GET /api/v1/pms/writeback-failures` (M, S) and `POST /api/v1/pms/writeback-failures/{id}/retry` (M, S). **Proposal — to decide (API-P5).**

---

## 6. Live updates (SSE)

**SSE is accepted (API-P10 / PI-24, D-007).** Plan §6 says "WebSocket or SSE".

`GET /api/v1/events/stream` — SSE (server-sent events: one-way live messages from the server to the browser).

| Rule | Source |
|---|---|
| Login by cookie (EventSource cannot send headers). | research F, MDN |
| Each message has an `id`. On reconnect the browser sends `Last-Event-ID` to resume. | research F (FastAPI SSE) |
| **Proposal — to decide (X1 now decided: Postgres, D-023):** the server uses Postgres NOTIFY only as a **"wake up" signal**. NOTIFY is sent only after commit, must be under 8,000 bytes, and is lost if nobody listens. So the message says *what changed* (for example `room 304`), and the screen **re-reads** the data. | research F |
| Only the user's own hotel. Staff get only their own tasks. | §2.3, plan §3 |
| HTTP/1.1 allows 6 connections per site. Use HTTP/2, or one stream per tab. | research F |
| Cloudflare Quick Tunnels do not support SSE; a named tunnel is needed for the demo. | research F; hosting is plan §10 decision 9 (open) |
| Screens must update within **5 seconds**. | plan §8 |

Message types (**Proposal — to decide (API-P6)**): `room.changed`, `task.changed`, `inspection.changed`, `repair.changed`, `approval.changed`, `clash`.

---

## 7. Other rules

- **Rate limits** on login, PIN, uploads and AI calls (plan §8; per-hotel AI limits, MASTER_PROMPT §10 P4). Numbers: **Proposal — to decide (API-P7)**.
- **AI routes** (photo check, voice note, staff intake) go through the AI gateway only. No AI route can set Ready (OWASP LLM06; MASTER_PROMPT §14). Staff intake makes a typed request that the cleaner **confirms** (plan §5).
- AI route paths (**Proposal — to decide (API-P11)**):
  - `POST /intake` (St) — free text or voice → typed request shown back. `POST /intake/{id}/confirm` (St) — the cleaner confirms; then the Orchestrator routes it (plan §5 "Staff intake").
  - Voice note: sent with `POST /damage-reports` (plan §7.4 "short note or voice note").
  - Photo check: no route of its own. It runs inside the server through the AI gateway after `POST /tasks/{id}/photos` (plan §5 #3).
- **Audit:** every change writes `audit_log` (who, when, why). Every agent run → `agent_runs`; every AI call → `ai_calls` (X7 — accepted).

---

## 8. Open points (all "Proposal — to decide")

| ID | What |
|---|---|
| API-P1 | All endpoint paths and names in this file |
| API-P2 | Status code list |
| API-P3 | Which settings belong to Manager vs Admin (final in PERMISSIONS.md) |
| API-P4 | Mock-PMS control endpoints |
| API-P5 | Write-back failure list endpoints |
| API-P6 | SSE message type names |
| API-P7 | Rate limit numbers |
| API-P8 | Keep the app-level hotel check next to RLS (research I) |
| API-P9 | Supervisor inspection photo upload route |
| API-P11 | AI route paths (staff intake, voice note) |
| PI-03, PI-04, PI-06, PI-07, PI-08, PI-09, PI-13 | See PLAN_ISSUES.md |
| B-Q11 | Apaleo webhook signing |
| X1 | Decided: Postgres jobs table, no Redis (D-023). Affects the worker, not the paths |
