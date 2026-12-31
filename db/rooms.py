"""P2-T08 (simple POC): change a room's occupancy, condition or flags, with one history row in the same step.

`reason` is kept for good: a short reason, never a guest name or other personal data.
Needs PostgreSQL 18 (RETURNING old./new.).
Who may set which value (PI-02, PI-18) and "only agent #4 sets Ready" come in P2-T10 and P2-T13.
"""

from sqlalchemy import Connection, text

# The next guest's arrival time, ignored once it is 12 hours old, so yesterday's time never makes a room look late.
# ponytail: no PMS arrivals yet; a person types the time. Cleared by hand or forgotten after 12 hours.
ARRIVAL = "(CASE WHEN r.arrival_at > now() - interval '12 hours' THEN r.arrival_at END)"
# A website booking (w) whose guest should be here: it holds rooms, its stay has begun and is not over, and nobody checked them in yet.
DUE_IN = ("(w.room_ids IS NOT NULL AND w.cancelled_at IS NULL AND w.checked_in_at IS NULL AND "
          "(SELECT (now() AT TIME ZONE hw.time_zone)::date FROM hotels hw WHERE hw.id = w.hotel_id) BETWEEN w.arrive AND w.leave - 1)")
# What the staff screens show: an empty room with such a booking is "Arrival today". Worked out when read, so a cancelled booking
# takes it away by itself. rooms.occupancy itself changes only when the guest checks in or out.
OCCUPANCY = (f"CASE WHEN r.occupancy = 'vacant' AND EXISTS (SELECT 1 FROM website_requests w WHERE w.hotel_id = r.hotel_id "
             f"AND r.id = ANY(w.room_ids) AND {DUE_IN}) THEN 'arrival_today' ELSE r.occupancy END")
# Out of service, the one rule for every screen, agent #1 and the website: set by hand (Change a room), or an open repair that
# says "Room cannot be sold", or a room the admin turned off (only the admin still sees that one). The repair never changes rooms.condition, so the cleaning status is still there afterwards.
BY_HAND = "r.condition IN ('out_of_order', 'out_of_service')"
OUT = (f"({BY_HAND} OR r.turned_off OR EXISTS (SELECT 1 FROM repairs br WHERE br.hotel_id = r.hotel_id AND br.room_id = r.id "
       "AND br.blocks_room AND br.fixed_at IS NULL))")
STATUS = f"CASE WHEN {OUT} AND NOT {BY_HAND} THEN 'out_of_service' ELSE r.condition END"  # the main status on every staff screen
# No inspection while a guest is staying (owner's rule, bug 23). r = the room, t = its newest task.
GUEST_IN = "r.occupancy IN ('occupied', 'due_out')"
# Rooms to inspect, and "Clean, not checked" on the Room board and the Dashboard: finished by a cleaner, waiting for a Pass or
# Fail; or passed but still Not ready (ISS-046, only a Fail is left).
TO_INSPECT = (f"(NOT {GUEST_IN} AND NOT {OUT} AND ((r.condition = 'clean' AND t.status <> 'ready') OR (r.condition = 'inspected' AND t.status = 'not_ready')) "
              "AND EXISTS (SELECT 1 FROM events_outbox fe WHERE fe.hotel_id = t.hotel_id AND fe.event_name = 'cleaning_done' AND fe.payload->>'task_id' = t.id::text))")
# Cleaned with the guest in: nobody inspects it, so nothing is waiting any more. The task itself stays Not ready (only agent #4 sets
# Ready, after a Pass) and is used again by the next cleaning or the checkout.
STAY_DONE = f"({GUEST_IN} AND r.condition IN ('clean', 'inspected') AND t.status = 'not_ready')"
FIELDS = {"occupancy", "condition", "dnd", "refused_service", "make_up_room", "late_checkout", "early_arrival", "vip", "arrival_at", "green_on"}


def change_room(c: Connection, hotel_id, room_id, by_type: str, by: str, reason: str, event_id=None, **changes):
    """Save the changes, add 1 to version and write one room_status_history row, inside the caller's transaction.

    The UPDATE locks the room row until the transaction ends. If the history row is refused, nothing is saved.
    A room that is missing or in another hotel raises NoResultFound.
    """
    if not changes or not changes.keys() <= FIELDS:
        raise ValueError(f"only these can change: {sorted(FIELDS)}")
    flags = ", ".join(f"{k}={v}" for k, v in changes.items() if k not in ("occupancy", "condition"))
    if flags:  # history has no flag columns, so name the flag and its new value in the reason
        reason = f"{reason} [{flags}]"
    sets = ", ".join(f"{k} = :{k}" for k in changes)  # keys come from FIELDS only, never from the caller's text
    return c.execute(
        text(f"WITH ch AS (UPDATE rooms SET {sets}, version = version + 1, updated_at = now(), updated_by = :by "
             "WHERE id = :r AND hotel_id = :h "
             "RETURNING old.condition AS from_c, new.condition AS to_c, old.occupancy AS from_o, new.occupancy AS to_o) "
             "INSERT INTO room_status_history (hotel_id, room_id, from_condition, to_condition, from_occupancy, "
             "to_occupancy, changed_by_type, changed_by, reason, event_id, created_by, updated_by) "
             "SELECT :h, :r, from_c, to_c, from_o, to_o, :t, :by, :why, :ev, :by, :by FROM ch RETURNING id"),
        {**changes, "h": hotel_id, "r": room_id, "t": by_type, "by": by, "why": reason, "ev": event_id},
    ).scalar_one()  # fmt: skip
