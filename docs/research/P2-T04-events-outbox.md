# P2-T04 — Standard events + outbox table (research and plan)

Date: 2026-12-10. Risk level: **Major** (database + migration).
**Version 2.** The owner asked for a simple POC (proof of concept) with **only five features**. This replaces version 1.

## 1. What I read (our own docs only; no web pages)

| Source | What it says |
|---|---|
| docs/EVENTS.md §1 | Events are saved in an **outbox** (a table) in the same database step as the change. The same event twice must do nothing: each event has an **idempotency key** (a unique label). |
| docs/DATA_MODEL.md §1, §3.7 | `events_outbox` has hotel_id, a status (`pending`, `sent`, `failed`) and UNIQUE(hotel_id, idempotency_key). |
| docs/research/C-multi-agent-design.md §3 | Transactional outbox: save the event in the same transaction as the change [C15]. |
| db/migrations/versions/0002, 0003 | How we build a table here: hotel_id, who/when columns, hotel wall (row-level security), and grants for the app login `hk_app`. |

## 2. The five features and how each is built

| # | Feature | How (smallest way) |
|---|---|---|
| 1 | **Events table** | New table `events_outbox`: `event_name` (for example `pms.checkout`, `room_ready`), `payload` (JSON), `idempotency_key`, `status`, plus the usual `id`, `hotel_id` and who/when columns. |
| 2 | **Outbox (same transaction)** | One small function `add_event(conn, ...)` in `db/events.py`. It uses the caller's own database step, so the change and its event are saved together or not at all. |
| 3 | **Duplicate protection** | Database rule UNIQUE(hotel_id, idempotency_key). `add_event` skips a repeat quietly (`ON CONFLICT DO NOTHING`), so the main change is not undone. |
| 4 | **Hotel security** | The same hotel wall as every other table. The app may read, add and change status. It may not delete. |
| 5 | **Event status** | `status` column, default `pending`. The database allows only `pending`, `sent` or `failed`. |

## 3. Files

| File | Change |
|---|---|
| `db/models.py` | Add one class `EventOutbox` (same style as `Room`). |
| `db/migrations/versions/0004_events_outbox.py` | New migration: table, rules, hotel wall, grants. Down = drop the table. |
| `db/events.py` | New, about 15 lines: `add_event(...)`. |
| `tests/test_events_outbox.py` | New. Written **first**. |

No other code file changes. Tracking docs are updated as usual (PROGRESS, phase-2, log, diary).

## 4. Tests (written before the code)

1. Change + event in one step: if the step fails, neither is saved.
2. Same key twice → one row, no error.
3. Hotel B cannot see hotel A's events and cannot add one for hotel A.
4. A new event is `pending`; it can become `sent` or `failed`; any other status is refused.
5. The app cannot delete an event.
6. Migration down then up still works (the existing test already covers every table).

## 5. Not built (the owner's rule: only the five features)

- No `causation_id`, `correlation_id`, `hop_count` (loop limit), `attempts`, `sent_at`, `last_error`, although docs/DATA_MODEL.md §3.7 lists them. After "go" I will record this as an owner decision (D-022) so the design doc and the build do not disagree.
- No fixed list of event names, and no check on payload fields.
- No sender (worker), no retries, no Kafka or RabbitMQ, no PMS link (D-020). The sender is P2-T05; skipping repeats on the reading side is P2-T06.

## 6. One risk to know

- **Guest data in the payload.** With no check on payload fields, nothing *stops* code from putting a guest name in an event. The rule "payload holds IDs only" will be written in `add_event` and kept in reviews. If you want a hard check later, it is about 5 lines.
- **Name style.** EVENTS.md writes `room_ready`, not `room.ready`. I keep `room_ready` to match the design docs.
