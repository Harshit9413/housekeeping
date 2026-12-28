"""Linen and laundry (0019): stock per linen type, dirty linen collected from a room,
laundry washed back to clean, and new linen added. Supervisor and manager run the store;
cleaners report dirty linen while they do a room. No guest data.
"""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text

from api.auth import Me, fail, require
from db import hotel_tx
from db.linens import LINEN_TYPES, move, stock

router = APIRouter(prefix="/api/v1/linens")


class LinenRow(BaseModel):
    linen_type: str
    current_stock_clean: int
    current_stock_dirty: int
    needed: int


class MoveIn(BaseModel):
    linen_type: Literal[LINEN_TYPES]
    qty: int = Field(ge=1, le=200, strict=True)


class CollectIn(MoveIn):
    room_id: uuid.UUID  # the room the dirty linen came from


@router.get("", response_model=list[LinenRow])
def linen_stock(me: Me = Depends(require("manager", "supervisor", "staff", "maintenance"))) -> list[dict]:
    """Clean and dirty stock per linen type, and how many clean ones the hotel needs."""
    with hotel_tx(me.hotel_id) as c:
        return stock(c, me.hotel_id)


@router.post("/collect-dirty", status_code=204)
def collect_dirty_linen(body: CollectIn, me: Me = Depends(require("staff", "maintenance"))) -> None:
    """A cleaner took `qty` dirty pieces out of a room and put clean ones in: dirty up, clean down (not below 0)."""
    with hotel_tx(me.hotel_id) as c:
        if not c.execute(text("SELECT 1 FROM rooms WHERE hotel_id = :h AND id = :r"), {"h": me.hotel_id, "r": body.room_id}).first():
            raise fail(404, "NOT_FOUND", "Room not found.")
        move(c, me.hotel_id, body.linen_type, "dirty_collected", body.qty, str(me.user_id), body.room_id)


@router.post("/washed", status_code=204)
def linen_washed(body: MoveIn, me: Me = Depends(require("manager", "supervisor", "maintenance"))) -> None:
    """The laundry washed `qty` pieces: dirty down, clean up."""
    with hotel_tx(me.hotel_id) as c:
        if not move(c, me.hotel_id, body.linen_type, "washed", body.qty, str(me.user_id)):
            raise fail(409, "NOT_ENOUGH_DIRTY", "Not enough dirty linen in the laundry.")


@router.post("/restock", status_code=204)
def linen_restock(body: MoveIn, me: Me = Depends(require("manager", "supervisor"))) -> None:
    """Add `qty` new clean pieces."""
    with hotel_tx(me.hotel_id) as c:
        move(c, me.hotel_id, body.linen_type, "restocked", body.qty, str(me.user_id))
