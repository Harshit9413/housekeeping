---
name: pms-adapter
description: How this project talks to a hotel PMS (Mews, Cloudbeds, OPERA, Apaleo, and our Mock PMS) — status mapping, webhooks, catch-up poll, outbox write-back, retries and the failure switchboard. Use this whenever you touch the PMS adapter, webhooks, pms_events, the outbox, the Mock PMS, or any condition write-back, even a one-field change, because PMS bugs silently show wrong rooms to the front desk.
---

# PMS adapter

The contract is in **docs/AGENT_CONTRACTS.md** (architect writes it, backend-engineer codes it, D-006 O4). Research and sources: docs/research/B-pms-integration.md. Events: docs/EVENTS.md.

## Basic rules

1. **We read occupancy, we never write it.** We write condition only.
2. **Webhook plus a catch-up poll** every few minutes. Why: webhooks can be lost.
3. **Treat every event as maybe duplicated and maybe out of order.** Dedupe on the event ID. Order by `occurred_at` / room version, not by arrival time.
4. **First real PMS is not OHIP/OPERA cloud.** It costs money even in test (research summary §2). Apaleo is the research pick, but that is not decided (P7).

## Status mapping (research B §2.1)

Send all 6 conditions where the PMS supports them (D-006 X5).

| Ours | Mews | Cloudbeds | OPERA | Apaleo |
|---|---|---|---|---|
| Dirty | Dirty | dirty | DI | Dirty |
| Pickup | none → send Dirty | vacantPickup | PU if enabled | none → send Dirty |
| Clean | Clean | clean | CL | CleanToBeInspected if hotel inspects, else Clean |
| Inspected | Inspected | inspected (only if setting on; docs conflict, B-Q12) | IP if enabled | Clean |
| Out of order | resource block | roomBlocked | postOutOfOrderRooms | maintenance OutOfOrder |
| Out of service | OutOfService | not verified | postOutOfServiceRooms | maintenance OutOfService |

Keep one mapping table per PMS in code, next to a test that checks each row. "Not verified" rows must raise a clear error, not guess.

## Receiving a webhook

1. Check the signature on the **raw body bytes**, with a constant-time compare and a 5-minute timestamp window. Why: re-parsed JSON changes bytes; slow compares leak secrets.
2. Insert into `pms_events` with `UNIQUE(hotel_id, pms_source, external_event_id)` and `ON CONFLICT DO NOTHING`.
3. Add the outbox/work row **in the same transaction**.
4. Reply 200 fast. A duplicate also gets 200. Do the work later.
5. Ignore echoes of our own writes (match on our idempotency key or room version).

Apaleo signing is **not verified** (B-Q11). Do not claim it is.

## Writing back (outbox)

- Every write goes through the outbox with an `Idempotency-Key`.
- Retry: backoff 1, 2, 4, 8, 16 s plus jitter.
- 429 → wait `Retry-After`. 401 → refresh the token once, then fail. 400 → no retry; use the mapping fallback or alert.
- After the last retry, put the item on a **"failed" list the supervisor can see**. Never drop it silently.
- The queue tech is **open (X1)**: Redis vs a Postgres queue (Procrastinate 3.12.0 or PgQueuer 2.3.1). Write the outbox so it does not depend on which one wins. Never arq.

## Mock PMS (keep it small)

Profiles: `generic`, `mews_like`, `cloudbeds_like`, `opera_like`, `apaleo_like`.

Events it can send: checkout, arrival/checkin, room_move, late_checkout, dnd_on/off, condition_changed_in_pms, room_blocked/unblocked.

Failure switchboard (each one a toggle used by tests): timeout, 500, 429, 401, 400, duplicate, out of order, lost event, slow ack, auto-dirty, echo, clash.

Why small: it exists to test our adapter, not to be a PMS. No booking engine, no rates, no guests beyond fake names.

## Tests you must have

- One test per switchboard failure, showing the right outcome (retry, skip, failed list, alert).
- Duplicate webhook → one row, two 200s.
- Out-of-order events → final state follows `occurred_at`/version.
- Echo of our own write → ignored.
- Every mapping row for every profile.
- Bad signature → 401, nothing stored.

Use real Postgres (testcontainers) for the dedupe and outbox tests; the UNIQUE constraint is the thing being tested. Debug flaky webhook tests with superpowers `systematic-debugging`, never with retries.
