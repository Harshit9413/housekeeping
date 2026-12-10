# P2-T06 — Same event twice is ignored: plan (simple POC)

Date: 2026-12-10 · Risk: Major (database, worker) · Status: approved by owner 2026-12-10; built

Sources: docs/EVENTS.md §1 ("the same event twice must never cause double work"), docs/AGENT_CONTRACTS.md §5.3,
docs/TRACEABILITY.md row 89, D-020 (catch-up poll removed), D-022 (outbox), D-023 (jobs).
No web research needed: this only joins two things we already built.

## What is already there

- P2-T04: `add_event()` saves an event once. The same key again is skipped quietly (it returns False).
  Tested by `test_same_event_twice_is_saved_once_and_does_not_undo_the_change`.
- P2-T05: a job runs once. Two workers never take the same job.

## The gap

Nothing yet turns a new event into work. If a later task adds the job by hand, a duplicate event could make a second job.

## What gets built (about 5 lines)

1. In `db/events.py` `add_event()`: when the event is new, also add one job `event.route` with payload `{"event_id": ...}`,
   in the same step (`add_job` from P2-T05). A duplicate event adds no job.
2. The worker has no `event.route` handler yet. The Orchestrator (P2-T10) adds it. Until then such a job ends as `failed`
   ("unknown kind"), the same as today.

## Not built

- The catch-up poll (removed with 2.1, D-020).
- A `processed_events` table (DATA_MODEL §4 proposal): not needed, the UNIQUE key on events does the job.
- The second guard, one agent run per event: that is UNIQUE(hotel_id, agent_name, input_event_id) in P2-T07.

## Tests first (tests/test_events_outbox.py)

- `test_webhook_same_event_once` (name kept from TEST_PLAN; there is no webhook now): the same event twice → 1 event, 1 job,
  and the handler runs once.
- A new event and its job are saved together or not at all (undone step → no event, no job).

## Files

Changed: db/events.py, tests/test_events_outbox.py, tracking docs. No migration.
