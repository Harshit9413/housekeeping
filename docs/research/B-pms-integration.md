# Research B: PMS integration (Mews, Cloudbeds, OPERA Cloud / OHIP, Apaleo)

**Plain summary (5 lines)**
1. All four PMSs (the hotel's main booking software) let an outside app read and write room cleanliness (Dirty / Clean), but each uses different words and calls.
2. Only Mews and OPERA have a real "Inspected" value. Apaleo has "Clean, to be inspected" instead. OPERA and Cloudbeds have "Pickup". Out of order is a separate "block" or "maintenance" record in three of the four PMSs.
3. DND (do not disturb) can be read or written only in Cloudbeds and OPERA. For Mews and Apaleo we found nothing ("Not verified").
4. All four can push events (webhooks), but deliveries can be lost or arrive out of order. So we should also poll from time to time to catch up.
5. For ₹0: Apaleo (free sandbox) and Mews (free public demo) are free to develop against. Cloudbeds is on request only. OPERA's OHIP is billed even in its sandbox. The POC should use a two-way mock PMS (proposal in §5).

Accessed date for every source in this file: **2026-12-07**.

## How to read this file

Each claim ends with a source number [Bn] and one label:

| Label | Meaning here |
|---|---|
| **Verified production use** | We have direct proof a real hotel uses it. *No claim reached this level, because we tested no API.* |
| **Officially documented capability** | The PMS maker's own developer docs say it. |
| **Experimental** | The docs mark it beta or restricted. |
| **Community** | Third-party pages, app-store listings, forums. |
| **Own recommendation** | Our idea. It is a **proposal / to decide**. |

Words used below:
- **API call**: a request our software sends to the PMS.
- **Webhook**: the PMS calls *us* when something changes.
- **Polling**: we ask the PMS again and again, "anything new?"
- **Sandbox**: a test hotel with fake data.

---

## 1. Each PMS in short

### 1.1 Mews (Connector API)
- **Read rooms**: `resources/getAll`. **Write condition**: `resources/update`, up to 1000 rooms per call. It sets `State` and an optional `StateReason` [B1]. *Officially documented capability.*
- **State values**: `Dirty`, `Clean`, `Inspected`, `OutOfService`, `OutOfOrder`. `OutOfOrder` **cannot** be set with `resources/update` [B1]. *Officially documented capability.*
- **Out of order** is done with **resource blocks**: get all / add / delete resource blocks [B2]. *Officially documented capability.*
- **Occupancy**: `resources/getOccupancyState` returns `Vacant`, `ReservedLocked`, `Reserved`, `InternalUse` or `OutOfOrder`. This call is **beta** (may change) [B1]. *Experimental.* Due out and arrival come from reservations (`reservations/getAll`) [B2]. *Officially documented capability.*
- **Auto-dirty**: the hotel can set rooms to turn Dirty at check-in or checkout, or after up to 7 vacant days (for Legionella, a water-borne germ) [B2]. *Officially documented capability.*
- **DND / make up room / refused**: not mentioned in the docs we read. **Not verified.**

### 1.2 Cloudbeds
- **Read**: `getHousekeepingStatus` returns per room [B3]:
  - `roomCondition`: `dirty` / `clean`. The docs table also lists `inspected`, but the formal value list leaves it out. This conflict is in Cloudbeds' own docs.
  - `roomOccupied` (yes / no)
  - `roomBlocked`: yes = Out of order
  - `frontdeskStatus`: `check-in` / `check-out` / `stayover` / `turnover` / `unused`
  - `doNotDisturb`, `refusedService`, `vacantPickup` (yes / no each)
  - `roomComments`, housekeeper.

  *Officially documented capability.*
- **Write**: `postHousekeepingStatus`. It takes the room condition plus optional DND, refused service, vacant pickup and comments [B4]. *Officially documented capability.*
- Housekeeping **certification** requires these calls: getRoomTypes, getRooms, getReservations / getReservation, getReservationNotes, getHousekeepingStatus, postHousekeepingStatus [B5]. *Officially documented capability.*
- **Floors**: no floor field. The room number is the free-text `roomName` [B5]. *Officially documented capability.*
- **Auto-dirty**: occupied rooms turn Dirty after 2 AM, and also on check-in and room move [B6]. *Officially documented capability (help centre).*
- **Out of service** as a separate value from Out of order: **Not verified.**

### 1.3 Oracle OPERA Cloud via OHIP (Oracle Hospitality Integration Platform)
- **Condition codes**: IP Inspected, CL Clean, PU Pickup, DI Dirty, plus OO Out of Order and OS Out of Service. **Inspected and Pickup are optional**, switched on by OPERA Controls [B7]. *Officially documented capability.*
- **Write condition**: `putRoomRelatedStatus`. *The same Oracle guide also writes `setRoomRelatedStatus`. Check the exact name in the API reference.* **Read**: `getHousekeepingOverview` [B8]. *Officially documented capability.*
- **Out of order / out of service**: `postOutOfOrderRooms` / `putOutOfOrderRooms` and `postOutOfServiceRooms` / `putOutOfServiceRooms`. OOO is removed from sellable stock. OOS stays sellable. Neither can be assigned to a guest [B8]. *Officially documented capability.*
- **DND / Make Up Room**: `setGuestHousekeepingServiceRequest` with `DoNotDisturb`, `MakeUpRoom` or `NoStatusSelected` (to clear). Active ones are read with `getHousekeepingOverview` [B9]. *Officially documented capability.*
  - Make Up Room is cleared at End of Day. DND is not.
  - Both are cleared at checkout and on a room move, unless an in-room switch interface controls them [B10].
- **Turndown status** (Required / NotRequired / Completed) also exists [B8]. It is out of POC scope.
- **Refused service**: **Not verified.**

### 1.4 Apaleo
- **Condition values**: `Clean`, `CleanToBeInspected`, `Dirty`. There is **no separate Inspected and no Pickup** [B11]. *Officially documented capability.*
- **Write condition**: `PUT /operations/v1/units-condition` with a list of `{id, condition}`. It needs the scope (permission) `operations.change-room-state` [B12]. *Officially documented capability.*
- **Out of order / service**: "maintenance" records. Call `POST /operations/v1/maintenances` (also bulk, PATCH and DELETE). The type is `OutOfService`, `OutOfOrder` or `OutOfInventory` [B12]. *Officially documented capability.* The availability search can count OutOfService units as available [B11]. *Officially documented capability.*
- **A marketplace app writes Clean / Dirty back** to Apaleo (YFCleaning) [B13]. *Community (app-store listing). It shows that the write path is used, but we did not verify it.*
- **DND / make up room / refused**: **Not verified.**

---

## 2. (a) Status mapping table: our states to each PMS

"Not verified" = the docs we read say nothing. All "how to map" choices marked *Own* are **proposals / to decide**.

### 2.1 Condition (ours, plan §4)

| Our condition | Mews | Cloudbeds | OPERA Cloud / OHIP | Apaleo |
|---|---|---|---|---|
| **Dirty** | `Dirty` via `resources/update` [B1] | `dirty` via `postHousekeepingStatus` [B4] | `DI` via `putRoomRelatedStatus` [B8] | `Dirty` via `PUT units-condition` [B12] |
| **Pickup** | No value. Not verified. *Own: send `Dirty`, or nothing (to decide).* | `vacantPickup = true` [B3][B4]. *Meaning may differ from ours (see file A, A-Q4).* | `PU`, only if the hotel turned it on [B7] | No value [B11]. *Own: send `Dirty`.* |
| **Clean** | `Clean` [B1] | `clean` [B4] | `CL` [B8] | *Own:* `CleanToBeInspected` if the hotel inspects, else `Clean` [B11] |
| **Inspected** | `Inspected` [B1] | `inspected`, only if the hotel setting is on. The docs conflict on this [B3][B6] | `IP`, only if the hotel turned it on [B7] | *Own:* `Clean` (Apaleo's top value) [B11] |
| **Out of order** | Resource block via "Add resource block". **Not** `resources/update` [B1][B2] | Room block. `roomBlocked = true` means OOO [B3]. Exact call to create a block: Not verified | `postOutOfOrderRooms` / `putOutOfOrderRooms` [B8] | Maintenance `OutOfOrder` via `POST /operations/v1/maintenances` [B12] |
| **Out of service** | `OutOfService` via `resources/update` [B1] | Not verified (no separate value seen) | `postOutOfServiceRooms` / `putOutOfServiceRooms` [B8] | Maintenance `OutOfService` [B12] |

Labels: every PMS cell with a source = *Officially documented capability*. Every "*Own*" mapping = *Own recommendation*.

### 2.2 Occupancy (ours, plan §4)

Occupancy comes **from** the PMS. We read it and never write it.

| Our occupancy | Mews | Cloudbeds | OPERA Cloud / OHIP | Apaleo |
|---|---|---|---|---|
| **Vacant / Occupied** | `resources/getOccupancyState` (beta) [B1] *Experimental*, or work it out from reservations [B2] | `roomOccupied` [B3] | Front-office status in `getHousekeepingOverview`. Exact field names: Not verified | Work it out from reservations (checked-in / checked-out) [B14]. A ready-made unit "occupied" field: Not verified |
| **Due out** | From reservation end date [B2] | `frontdeskStatus = check-out` (or `turnover`) [B3] | Not verified | From reservation departure date [B14] |
| **Arrival** | From reservation start date [B2] | `frontdeskStatus = check-in` (or `turnover`) [B3] | Not verified | From reservation arrival date [B14] |

### 2.3 Flags (ours, plan §4)

| Our flag | Mews | Cloudbeds | OPERA Cloud / OHIP | Apaleo |
|---|---|---|---|---|
| **DND** | Not verified | `doNotDisturb` (read and write) [B3][B4] | `setGuestHousekeepingServiceRequest` = `DoNotDisturb`, plus the event GUEST SERVICE STATUS REQUEST [B9] | Not verified |
| **Refused** | Not verified | `refusedService` (read and write) [B3][B4] | Not verified | Not verified |
| **Make up room** | Not verified | Not verified | `MakeUpRoom` (same call and event) [B9] | Not verified |

*Own recommendation*: flags live in our app. When a PMS supports a flag, we read it (and, if the hotel wants, write it). Otherwise flags are set only in our app.

### 2.4 Events we need (checkout, arrival, room move, late checkout, DND)

| Event | Mews | Cloudbeds | OPERA / OHIP | Apaleo |
|---|---|---|---|---|
| Checkout | `ServiceOrderUpdated` webhook / `Reservation` WebSocket, then fetch the reservation [B2][B15] | `reservation/status_changed` → `checked_out` [B16] | Not verified (specific business event name not found) | `reservation/checked-out` [B14] |
| Arrival / check-in | Same as checkout [B2][B15] | `reservation/status_changed` → `checked_in` [B16] | Not verified | `reservation/checked-in` [B14] |
| Room move | Same as checkout. Whether it fires on a room change: Not verified | `reservation/accommodation_changed` [B16] | Not verified as an event. OPERA clears DND / MUR on a move [B10] | `reservation/unit-assigned` / `unit-unassigned` [B14] |
| Late checkout | Same as checkout. Not verified for a date change | `reservation/dates_changed` [B16] | Not verified | `reservation/amended` or `changed`. Whether a departure-time change fires it: Not verified [B14] |
| DND | Not verified | No DND event seen. Read via polling [B3][B16] | GUEST SERVICE STATUS REQUEST [B9] | Not verified |
| Room condition changed (by someone else) | `ResourceUpdated` = "any change". The payload holds only the room ID, so you fetch the room afterwards [B15] | `housekeeping/room_condition_changed` (dirty / clean / inspected) [B16] | UPDATE ROOM STATUS [B8] | `unit/changed` exists. Whether a condition change fires it: Not verified [B14] |
| Out of order changed | `ResourceBlockUpdated` [B15] | `roomblock/created`, `removed`, `details_changed` [B16] | NEW / UPDATE OUT OF ORDER, NEW / UPDATE OUT OF SERVICE [B8] | `maintenance/created`, `changed`, `deleted` [B14] |

---

## 3. (b) Webhook vs polling

| PMS | Push (webhook) | How reliable it is (per the docs) | Polling option | Own recommendation |
|---|---|---|---|---|
| **Mews** | General Webhooks (one URL per integration, set up by Mews) and WebSockets [B15][B2] | Must answer within **5 s**. Resent "after a few minutes", then **discarded** after repeated failures. Order and duplicates not stated [B17] | `resources/getAll`, `resourceBlocks/getAll`, `reservations/getAll` [B1][B2] | Webhook + regular catch-up polling |
| **Cloudbeds** | Webhooks for reservation, housekeeping and room block events [B16] | Retry every **1 min**, **5 tries**, then stops. **Order not guaranteed.** Answer fast: handlers slower than about 2 s may be treated as failed [B16] | `getHousekeepingStatus`, `getReservations` [B3][B5] | Webhook + catch-up polling (also needed for DND, which has no event) |
| **OPERA / OHIP** | Streaming Business Events. Needs the Streaming API and the "Housekeeping Board" control switched on [B8][B9] | Not verified (retry policy not read) | `getHousekeepingOverview` [B8][B9] | Streaming + polling. **Costs money** (see §4) |
| **Apaleo** | Webhook API: reservation, unit, maintenance topics [B14] | **At least once** (duplicates possible), **not in order** (sort by timestamp), resent up to 3 times, then retried for up to 24 h. Usually arrives within 60 s [B18] | Units with `unitCondition` filter [B11]. Maintenances list [B12] | Webhook + catch-up polling (condition change event Not verified) |

*Own recommendation (all PMSs)*:
1. Use webhooks for speed.
2. Run a **catch-up poll every few minutes** that compares the PMS with our data and fixes gaps.
3. Treat every event as possibly **duplicated** and **out of order**.
4. Remember each event's ID so it is processed once.
5. Use the PMS timestamp to drop older news.

This differs from plan §6, which polls "only where a PMS has no webhooks". See B-Q5.

---

## 4. (c) Sandbox access and cost (budget ₹0)

| PMS | Test access | Cost to us | Fits ₹0? | Source | Label |
|---|---|---|---|---|---|
| **Apaleo** | Developer account "free of charge", which "serves as your sandbox". Ask via api@apaleo.com. A single-hotel client needs no developer account. | Free | **Yes** | [B19], [B20] | Officially documented capability |
| **Mews** | Two public demo environments (`https://api.mews-demo.com`, `wss://ws.mews-demo.com`), with test tokens printed in the docs. "Completely public", so no real data. | Demo: no cost stated. Certification later needs a 48-hour demo run plus a ~2-week pilot. Marketplace fees are not published. | **Yes for development** | [B21], [B22] | Officially documented capability |
| **Cloudbeds** | Sandbox on email request (staging `api.cloudbeds-stage.com`). A test account "does not guarantee access to Marketplace". | Developer cost not stated. Hotels need a Premium / Enterprise plan or a paid add-on for API use (price not published). | **Maybe.** Access is not guaranteed | [B23], [B24], [B25] | Officially documented capability |
| **OPERA / OHIP** | Partner sandbox (hotel code SAND01). "API usage is billed based on consumption, regardless of the environment" (sandbox included). Not usable on a free-tier Oracle account. | **Paid** | **No** | [B26], [B27], [B28] | Officially documented capability |
| Open-source PMSs (QloApps, Kamra PMS, OCA/pms) | Self-hosted. Housekeeping in QloApps is a paid add-on. | Free core | Possible extra test target | [B29] | Community |

*Own recommendation*:
1. Build and test against our **mock PMS** first (POC rule: no real PMS).
2. If a real PMS test is wanted, try **Apaleo** first, then the **Mews demo**. Both are free.
3. Cloudbeds only if access is granted.
4. OHIP not under ₹0.

The final choice stays with the owner (plan §10, decision 3).

---

## 5. (d) Mock PMS design: **Proposal — to decide**

> Everything in this section is **Own recommendation**. Nothing here is decided.

**Goal:** a small fake PMS that behaves like a real one in both directions. It lets the POC test the adapter, events, write-back and retries with no real PMS and no cost.

### 5.1 Parts

1. **Room store.** 50 rooms (plan §9) with room type, floor, occupancy, condition, flags and current reservation, plus a `version` number per room.
2. **Event sender (IN to our app).** Sends webhooks to our receiver. It can be driven by:
   - **Buttons / API** to fire one event now.
   - **Scenario scripts**, for example "busy morning": 20 checkouts between 08:00 and 11:00, 5 late checkouts, 2 room moves, 3 DND on, 1 DND off, 15 arrivals from 14:00. Time can run faster than real time.
3. **Write-back receiver (OUT from our app).** Accepts condition updates, out-of-order blocks and flag updates the way a real PMS would.
4. **Capability profile.** A switch that makes the mock act like one PMS:
   - `generic`: all values supported
   - `mews_like`: OOO only via blocks, no DND
   - `cloudbeds_like`: DND / refused fields, no OOS, no floors
   - `opera_like`: Inspected and Pickup can be switched off
   - `apaleo_like`: Clean / CleanToBeInspected / Dirty only, maintenance types

   With the profile, the adapter's mapping rules (§2) can be tested before any real PMS.
5. **Failure switchboard.** Turns on the bad behaviour listed in §5.4.
6. **Catch-up endpoint.** "Give me all rooms now", for the reconciliation poll.
7. **Log.** Every event sent and every write received, with time and result. The owner can see what happened.

### 5.2 Events the mock sends (IN)

| Event | Key data |
|---|---|
| `checkout` | room, reservation, time |
| `arrival` (expected) and `checkin` | room, reservation, expected time |
| `room_move` | old room, new room, reservation |
| `late_checkout` | room, old departure time, new departure time |
| `dnd_on` / `dnd_off` | room, time |
| `condition_changed_in_pms` | room, new condition, changed by (e.g. "front desk" or "auto-dirty job") |
| `room_blocked` / `room_unblocked` | room, OOO or OOS, from, to, reason |

Every event carries:
- `event_id`: unique, used to drop duplicates
- `occurred_at`: PMS time, used for ordering
- `room_version`

### 5.3 Write-back the mock accepts (OUT)

- **Set condition**: room + condition + `Idempotency-Key` (a unique key, so sending the same request twice has no extra effect).
  - Answer OK: the mock applies the change once and returns the new version.
  - Answer "not supported in this profile": for example Inspected in `apaleo_like`.
- **Create / end an out-of-order or out-of-service block.**
- **Set flag** (only where the profile allows it).
- The mock **records the source** of each change ("our app" or "PMS user"). It does **not** echo our own writes back as new events, unless the "echo" failure is switched on. That lets us test loop protection.

### 5.4 Failures it can simulate (to test retries)

| Failure | What the mock does | What our app should do (proposal) |
|---|---|---|
| Timeout | Waits longer than our time limit, then maybe applies the change anyway | Retry with the same Idempotency-Key, so no double change |
| Server error | Returns 500 / 503 | Retry with growing waits (e.g. 1 s, 2 s, 4 s, 8 s, 16 s, plus a little randomness), then stop and alert the supervisor |
| Rate limit | Returns 429 with "retry after N seconds" | Wait N seconds, then retry |
| Expired login | Returns 401 | Refresh the token once, then retry |
| Rejected value | Returns 400, e.g. Inspected not allowed | Do not retry. Apply the mapping fallback or alert |
| Duplicate event | Sends the same `event_id` twice | Process once |
| Out-of-order events | Sends `checkin` before `checkout`, etc. | Use `occurred_at` / version. Ignore older news |
| Lost event | Drops an event silently | The catch-up poll finds and fixes the gap |
| Slow acknowledgement | Our receiver takes too long and the mock resends (like Mews 5 s, Cloudbeds ~2 s) | Reply "received" first, process afterwards |
| PMS auto-dirty | Turns rooms Dirty at a set time (like Cloudbeds 2 AM, Mews auto-dirty) | No write loop. Show "changed by PMS" in history |
| Echo | Sends our own write back as an event | Recognise our own change and ignore it |
| Clash | A front-desk user changes a room while our write is in flight | Keep both in history. Flag to the supervisor (ties to PI-05) |

### 5.5 How our side sends write-backs (proposal)

- Save each write-back in an **outbox** (a table of messages still to send) in the same database step as the status change, so nothing is lost if the app crashes.
- A worker sends outbox items with the retry rules in §5.4.
- After the last failed try, the item goes to a "failed" list that the supervisor sees.
- Each item has its own Idempotency-Key.

### 5.6 Size

Keep the mock small: one service, one data file or table, a simple admin page or command line to fire events and flip failures. *Ponytail note*: no real auth, no multi-hotel support and no UI polish until a real PMS test needs them.

---

## Sources (all accessed 2026-12-07)

- [B1] Mews Connector API, Resources, https://docs.mews.com/connector-api/operations/resources
- [B2] Mews Connector API, Housekeeping use case, https://docs.mews.com/connector-api/use-cases/housekeeping
- [B3] Cloudbeds API, getHousekeepingStatus, https://developers.cloudbeds.com/reference/get_gethousekeepingstatus-2
- [B4] Cloudbeds API, postHousekeepingStatus, https://developers.cloudbeds.com/reference/post_posthousekeepingstatus-2
- [B5] Cloudbeds, Housekeeping & staff management (certification), https://developers.cloudbeds.com/docs/housekeeping-staff-management
- [B6] Cloudbeds help centre, housekeeping statuses (updated 6 Nov 2026), https://myfrontdesk.cloudbeds.com/hc//articles/25695101078427
- [B7] Oracle OPERA Cloud 24.3, Room Management, https://docs.oracle.com/en/industries/hospitality/opera-cloud/24.3/ocsuh/c_housekeeping_room_management.htm
- [B8] Oracle OHIP, Housekeeping & OOO/OOS integration guide: business context, workflows, prerequisites, https://docs.oracle.com/en/industries/hospitality/integration-platform/hsooo/c_business_context.htm (and t_workflow_updating_housekeeping_room_status.htm, t_workflowreceive_room_status_updates_from_opera_cloud.htm, r_prerequisites.htm in the same folder)
- [B9] Oracle OHIP, Guest Service Status integration guide, https://docs.oracle.com/en/industries/hospitality/integration-platform/hssig/c_business_context.htm
- [B10] Oracle OPERA, Guest Service Status, https://docs.oracle.com/cd/E81346_01/doc.183/e81527/c_housekeeping_guest_service_status.htm
- [B11] Apaleo Availability API (swagger), https://api.apaleo.com/swagger/availability-v1/swagger.json
- [B12] Apaleo Operations API (swagger), https://api.apaleo.com/swagger/operations-v1/swagger.json
- [B13] Apaleo Store, YFCleaning, https://store.apaleo.com/apps/yfcleaning
- [B14] Apaleo, Webhook configuration (topics and events), https://apaleo.dev/guides/webhook/configuration.html
- [B15] Mews, General Webhooks, https://docs.mews.com/connector-api/events/wh-general
- [B16] Cloudbeds, Webhooks, https://developers.cloudbeds.com/docs/webhooks-1
- [B17] Mews, Webhooks FAQ, https://docs.mews.com/connector-api/events/wh-faq
- [B18] Apaleo, Webhook best practices, https://apaleo.dev/guides/webhook/best-practices.html
- [B19] Apaleo, API overview, https://apaleo.dev/guides/api/overview.html
- [B20] Apaleo, API terms of use / open APIs, https://apaleo.com/api-terms-of-use and https://apaleo.com/open-apis
- [B21] Mews, Environments, https://docs.mews.com/connector-api/guidelines/environments
- [B22] Mews, Certification, https://docs.mews.com/connector-api/your-journey/certification
- [B23] Cloudbeds, Request your sandbox, https://developers.cloudbeds.com/docs/request-your-sandbox
- [B24] Cloudbeds, Getting started as a partner, https://developers.cloudbeds.com/docs/getting-started-as-a-partner-in-5-steps
- [B25] Cloudbeds, API page, https://www.cloudbeds.com/api/
- [B26] Oracle OHIP FAQs, https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipu/c_faqs.htm
- [B27] Oracle OHIP partner sandbox quick start, https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipu/t_quick_start_for_partners_using_the_partner_sandbox.htm
- [B28] Oracle OHIP licensing guide, https://docs.oracle.com/en/industries/hospitality/integration-platform/ohipl/c_licensing_guide_licensing_information.htm
- [B29] Earlier notes: research_notes/Housekeeping multi agent platform design/competitors_and_production_ai.md (QloApps OSL-3.0, Kamra PMS Apache-2.0, OCA/pms)

---

## Open questions / plan issues found

These are new. They do not repeat PI-01 to PI-17. All fixes are **proposals / to decide**.

| ID | Issue | Proposed fix (proposal) |
|---|---|---|
| B-Q1 | Plan §4 says condition is "sent back to the PMS" for all six values, including Pickup and Out of service. Plan §6 lists write-back for only four: Clean / Inspected / Dirty / Out of order. The two parts disagree. | Write back all six where the PMS supports them (Mews, OPERA and Apaleo support OOS). Use the fallbacks in §2.1 where it does not. |
| B-Q2 | Apaleo has no "Inspected". Its top value is `Clean`, with `CleanToBeInspected` below it. Mews and OPERA have Inspected, but in OPERA it can be switched off. | Add a per-PMS mapping setting. For Apaleo, send our Clean → `CleanToBeInspected` and our Inspected → `Clean`. Fits with PI-04. |
| B-Q3 | Out of order is not a simple status in Mews (resource block), Cloudbeds (room block) or Apaleo (maintenance). These need a **start and end time** and a reason. The plan's repair flow does not give an expected end time. | The Maintenance agent asks for an expected end time when it blocks a room. Default to be decided. |
| B-Q4 | Flags (DND, Refused, Make up room) can be exchanged only with Cloudbeds (DND, refused) and OPERA (DND, make up room). Nothing was found for Mews or Apaleo. The plan does not say whether flags come from the PMS or only from our app. | Flags are owned by our app. Read them from the PMS when supported. Write them back only if the hotel asks. |
| B-Q5 | Plan §6 says polling only "where a PMS has no webhooks". All four have webhooks, but Mews discards and Cloudbeds stops after 5 tries, and order is not guaranteed. | Always add a catch-up poll, plus de-duplication by event ID. |
| B-Q6 | Room move and late checkout are needed events, but they are not named in plan §4 / §5 as standard events. | Add `room_move` and `late_checkout` to the standard event list (the mock sends both). |
| B-Q7 | PMS auto-dirty jobs (Cloudbeds 2 AM, Mews check-in / checkout / 7-day rule) change rooms without us. This can clash with our condition or cause write loops. | Record the source of each change. Never write back a change that came from the PMS. Show "changed by PMS" in history. |
| B-Q8 | Due out and Arrival are not PMS statuses. They come from reservation dates (Cloudbeds alone gives `frontdeskStatus`). | The adapter works them out from reservations. Document this in ROOM_STATES.md. |
| B-Q9 | Cloudbeds has no floor field, and room numbers are free text. The POC's floor plan (PI-14) cannot come from that PMS. | Keep floors in our own room table. Map them by room number. |
| B-Q10 | OHIP is billed even in its sandbox. Under a ₹0 budget it cannot be the first real PMS (plan §10 decision 3). | The owner decides. The research suggests Apaleo, then Mews. |
| B-Q11 | Mews `ResourceUpdated` carries only the room ID. Apaleo `unit/changed` may not fire on condition changes (Not verified). Both mean extra fetch calls. | The adapter fetches the room after each such event, and the catch-up poll covers the rest. |
| B-Q12 | Cloudbeds' own docs conflict on whether `inspected` is a valid `roomCondition` value. | Test in the sandbox before relying on it. Fall back to `clean`. |
| B-Q13 | OPERA turndown status exists, but turndown is not in plan scope. | Out of POC scope. Note it for later. |
