"""Linen and laundry stock per hotel (0019).

`linens`: one row per linen type per hotel, with clean and dirty stock. The row is made on the first change.
`laundry_movements`: add-only log of every stock change.

Flow: new linen is added (clean up), a cleaner collects dirty linen from a room (dirty up, and the clean
pieces put in the room come off the store, down to 0: dirty linen is counted even when no clean linen is left), the laundry washes it (dirty → clean).
"""

from sqlalchemy import Connection, text

LINEN_TYPES = ("sheets", "pillowcases", "bath_towels", "hand_towels", "washcloths", "bath_mats", "duvet_covers")
# direction → what one piece does to (clean, dirty)
EFFECT = {"dirty_collected": (-1, 1), "washed": (1, -1), "restocked": (1, 0)}


def stock(c: Connection, hotel_id) -> list[dict]:
    """Every linen type, also those never used (zero). `needed` = the par level per room × all rooms in use."""
    return [
        dict(r) for r in c.execute(
            text("SELECT t.linen_type, coalesce(l.current_stock_clean, 0) AS current_stock_clean, "
                 "coalesce(l.current_stock_dirty, 0) AS current_stock_dirty, "
                 "coalesce(l.par_level_per_room, 1) * (SELECT count(*) FROM rooms WHERE hotel_id = :h AND NOT turned_off) AS needed "
                 "FROM unnest(CAST(:types AS text[])) WITH ORDINALITY AS t(linen_type, n) "
                 "LEFT JOIN linens l ON l.hotel_id = :h AND l.linen_type = t.linen_type ORDER BY t.n"),
            {"h": hotel_id, "types": list(LINEN_TYPES)},
        ).mappings()
    ]


def move(c: Connection, hotel_id, linen_type: str, direction: str, qty: int, by: str, room_id=None) -> bool:
    """Change the stock and log it. False (and nothing changed) when there is not that much dirty linen to wash."""
    clean, dirty = EFFECT[direction]
    args = {"h": hotel_id, "t": linen_type, "dir": direction, "q": qty, "clean": clean * qty, "dirty": dirty * qty, "by": by, "r": room_id}
    c.execute(
        text("INSERT INTO linens (hotel_id, linen_type, created_by, updated_by) VALUES (:h, :t, :by, :by) "
             "ON CONFLICT (hotel_id, linen_type) DO NOTHING"), args)
    changed = c.execute(
        text("UPDATE linens SET current_stock_clean = greatest(current_stock_clean + :clean, 0), current_stock_dirty = current_stock_dirty + :dirty, "
             "updated_at = now(), updated_by = :by WHERE hotel_id = :h AND linen_type = :t "
             "AND current_stock_dirty + :dirty >= 0"), args).rowcount
    if not changed:
        return False
    c.execute(
        text("INSERT INTO laundry_movements (hotel_id, linen_type, qty, direction, room_id, created_by, updated_by) "
             "VALUES (:h, :t, :q, :dir, :r, :by, :by)"), args)
    return True
