"""Minibar use: what the cleaner saw used at Finish (api/tasks.py). The front desk decides once: charged or not charged.
No prices and no PMS posting in the POC: the desk charges in the PMS by hand. Never a guest name."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text

from api.auth import Me, fail, require
from db import hotel_tx

router = APIRouter(prefix="/api/v1")
DESK = ("front_desk", "manager")


class DecideIn(BaseModel):
    outcome: Literal["charged", "waived"]


@router.get("/minibar")
def to_decide(me: Me = Depends(require(*DESK))) -> list[dict]:
    """Not decided yet. Departures first: that guest has already left, so charge before the bill is closed."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text("SELECT m.id, r.number, m.item, m.qty, m.cleaning_type, m.created_at FROM minibar_uses m "
                              "JOIN rooms r ON r.hotel_id = m.hotel_id AND r.id = m.room_id WHERE m.outcome IS NULL "
                              "ORDER BY m.cleaning_type = 'stayover', m.created_at DESC")).mappings().all()  # fmt: skip
    return [dict(r) for r in rows]


@router.post("/minibar/{use_id}", status_code=204)
def decide(use_id: uuid.UUID, body: DecideIn, me: Me = Depends(require(*DESK))) -> None:
    with hotel_tx(me.hotel_id) as c:
        r = c.execute(text("UPDATE minibar_uses SET outcome = :o, decided_at = now(), decided_by = :by, updated_at = now(), "
                           "updated_by = :by WHERE id = :m AND outcome IS NULL RETURNING id"),
                      {"o": body.outcome, "by": str(me.user_id), "m": use_id}).first()  # fmt: skip
        if r is None:
            known = c.execute(text("SELECT 1 FROM minibar_uses WHERE id = :m"), {"m": use_id}).first()
            raise fail(409, "ALREADY_DONE", "Already decided.") if known else fail(404, "NOT_FOUND", "Not found.")
