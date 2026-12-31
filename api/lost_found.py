"""Lost & Found: log a found item, keep it on a shelf, match a guest's loss report, return it (two people + ID check)
or dispose of it after the holding time (30 days, valuable 90).

Every change is one events_outbox row (the chain of custody: item_found, item_moved, loss_reported, return_requested,
return_rejected, item_returned, item_disposed; loss_matched, loss_closed) and one audit_log row, in the same transaction.
No worker agent: the Orchestrator skips these events. Never a guest name (guest_ref = booking reference only, and never
copied into the audit log, which cannot be cleaned) and never an ID image (only "ID checked" is kept).
"""

import datetime
import hashlib
import os
import re
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text

from api.admin import LOST_DAYS, VALUABLE_DAYS, Text, note
from api.auth import Me, fail, require
from api.photos import DECODE, MAX_PHOTO, clean
from db import hotel_tx
from db.events import add_event
from db.photos import photo_path

router = APIRouter(prefix="/api/v1")

CATEGORIES = ("electronics", "jewellery", "money", "documents", "clothing", "keys", "other")
LOGGERS = ("staff", "supervisor", "front_desk", "manager")  # may log a found item
VIEWERS = ("front_desk", "supervisor", "manager")  # may list items and move them
DESK = ("front_desk", "manager")  # guest side: photos, guest_ref, loss reports, return requests
MAX_ITEM_PHOTOS = 5  # per item, retakes included; stops filling the disk
# A booking reference: letters, digits, - _ / only. Never a name, phone or e-mail (no space, @ or +).
GuestRef = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9/_-]{1,50}$")]
SHORT = {"the", "and", "with", "for", "from", "has", "was", "near", "one"}  # words that say nothing about the item


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # an unknown field (an ID photo, a guest name) is refused, never dropped


class ItemIn(Strict):
    room_id: uuid.UUID | None = None
    place: Text(100) | None = None  # where found when not in a room, e.g. "lobby"
    description: Text(500)
    category: Literal[CATEGORIES]
    valuable: bool = False
    storage_place: Text(100) | None = None


class StorageIn(Strict):
    storage_place: Text(100)
    reason: Text(200) | None = None  # needed for a valuable item; kept in the history
    leaves_safe: bool = False  # the person was told that a valuable item leaves the safe


class ReportIn(Strict):
    description: Text(500)
    category: Literal[CATEGORIES]
    room_id: uuid.UUID | None = None
    lost_on: datetime.date | None = None
    guest_ref: GuestRef | None = None


class ReturnIn(Strict):
    guest_ref: GuestRef
    id_checked: bool  # the desk saw the guest's ID; nothing of the ID is sent or kept
    report_id: uuid.UUID | None = None  # the guest's loss report this item matches: it becomes "matched"


class DisposeIn(Strict):
    reason: Literal["donated", "destroyed"]


def is_safe(place: str | None) -> bool:
    """ponytail: storage places are free text, so a safe is a place with the word "safe" in its name ("Desk safe", "Safe 2").
    A list of storage places with an "is a safe" switch needs a new table (a migration)."""
    return bool(re.search(r"\bsafe\b", place or "", re.I))


def room_exists(c, room_id) -> None:
    if room_id and c.execute(text("SELECT 1 FROM rooms WHERE id = :r"), {"r": room_id}).first() is None:
        raise fail(404, "NOT_FOUND", "Room not found.")


def held_item(c, me: Me, item_id, *, own=False):
    """The item, locked, while it is still held; another hotel's item (or, with own, a cleaner's look at
    someone else's item) is 404."""
    mine = "AND created_by = :u" if own and me.role == "staff" else ""
    i = c.execute(text(f"SELECT * FROM lost_items WHERE id = :i {mine} FOR UPDATE"),
                  {"i": item_id, "u": str(me.user_id)}).mappings().first()  # fmt: skip
    if i is None:
        raise fail(404, "NOT_FOUND", "Item not found.")
    if i["status"] != "held":
        raise fail(409, "WRONG_STATE", f"This item is already {i['status']}.")
    return i


def change(c, me: Me, item_id, sets: str, args: dict, event: str, payload: dict, before=None, key=None) -> None:
    """Update the item, then its event and audit row, all in the caller's transaction."""
    row = c.execute(text(f"UPDATE lost_items SET {sets}, updated_at = now(), updated_by = :by WHERE id = :i RETURNING *"),
                    args | {"i": item_id, "by": str(me.user_id)}).mappings().one()  # fmt: skip
    add_event(c, me.hotel_id, event, key or f"{event}:{item_id}", {"item_id": str(item_id)} | payload, by=str(me.user_id))
    note(c, me, f"lost_item.{event}", "lost_items", item_id, {k: row[k] for k in args if k != "guest_ref"} | payload, before)


@router.post("/lost-items", status_code=201)
def log_item(body: ItemIn, me: Me = Depends(require(*LOGGERS))) -> dict:
    """A found item. hold_until = now + the hotel's holding days (default 30), at least 90 if valuable."""
    if body.room_id is None and body.place is None:
        raise fail(400, "BAD_INPUT", "Say the room or the place where it was found.")
    with hotel_tx(me.hotel_id) as c:
        room_exists(c, body.room_id)
        row = c.execute(text(
            "INSERT INTO lost_items (hotel_id, room_id, place, description, category, valuable, storage_place, hold_until, "
            "created_by, updated_by) SELECT :h, :room_id, :place, :description, :category, :valuable, :storage_place, "
            "now() + make_interval(days => greatest(coalesce(lost_item_hold_days, :usual), CASE WHEN :valuable THEN :least ELSE 1 END)), :by, :by "
            "FROM hotels WHERE id = :h RETURNING id, hold_until"),
            body.model_dump() | {"h": me.hotel_id, "by": str(me.user_id), "usual": LOST_DAYS, "least": VALUABLE_DAYS}).one()  # fmt: skip
        payload = {"category": body.category, "valuable": body.valuable} | ({"room_id": body.room_id} if body.room_id else {})
        add_event(c, me.hotel_id, "item_found", f"item_found:{row.id}", payload | {"item_id": str(row.id)}, by=str(me.user_id))
        note(c, me, "lost_item.item_found", "lost_items", row.id, body.model_dump() | {"hold_until": row.hold_until})
    return {"id": str(row.id), "hold_until": row.hold_until}


@router.get("/lost-items")
def list_items(status: Literal["held", "returned", "disposed"] | None = None, past_hold: bool = False,
               me: Me = Depends(require(*VIEWERS, "admin"))) -> list[dict]:  # fmt: skip
    """Newest first (the admin only views). past_hold: only items whose holding time is over (ready to dispose). No photo ids are sent:
    the photo is fetched by item id, never by a supervisor."""
    with hotel_tx(me.hotel_id) as c:
        rows = c.execute(text(
            "SELECT i.id, i.room_id, r.number, i.place, i.description, i.category, i.valuable, i.storage_place, i.hold_until, "
            "i.status, i.guest_ref, i.return_requested_at, i.id_checked, i.returned_at, i.disposed_at, i.created_at, "
            "EXISTS (SELECT 1 FROM photos p WHERE p.lost_item_id = i.id) AS has_photo, "
            "i.return_requested_by = :me AS asked_by_me, ar.name = 'manager' AS asked_by_manager, "
            "au.display_name AS return_requested_name, bu.display_name AS return_approved_name "  # none = not recorded, never guessed
            "FROM lost_items i LEFT JOIN rooms r ON r.id = i.room_id LEFT JOIN users au ON au.id::text = i.return_requested_by "
            "LEFT JOIN roles ar ON ar.id = au.role_id LEFT JOIN users bu ON bu.id::text = i.return_approved_by "
            "WHERE (CAST(:s AS text) IS NULL OR i.status = :s) AND (NOT :past OR i.hold_until <= now()) "
            "ORDER BY i.created_at DESC, i.id DESC LIMIT 500"), {"s": status, "past": past_hold, "me": str(me.user_id)}).mappings()  # fmt: skip
        # ponytail: LIMIT 500 and no paging; add paging when a hotel keeps more items than that
        out = [dict(x) for x in rows]
    if me.role not in DESK:
        for x in out:
            x.pop("guest_ref")  # the booking reference is for the guest side only
    return out


@router.get("/lost-items/audit")
def audit_history(item_id: uuid.UUID | None = None, me: Me = Depends(require("admin"))) -> list[dict]:
    """Admin view of the audit rows, newest first: one item's history, or the latest 200 for all items. Never the
    booking reference, never an id (the person's name and the room's number are sent instead)."""
    with hotel_tx(me.hotel_id) as c:
        if item_id and not c.execute(text("SELECT 1 FROM lost_items WHERE id = :i"), {"i": item_id}).first():
            raise fail(404, "NOT_FOUND", "Item not found.")
        rows = c.execute(text(
            "SELECT a.id, a.action, a.at, a.row_id AS item_id, i.description, u.display_name AS who, r.number, "
            "a.after, a.before FROM audit_log a JOIN lost_items i ON i.id = a.row_id LEFT JOIN rooms r ON r.id = i.room_id "
            "LEFT JOIN users u ON a.actor_type = 'user' AND u.id::text = a.actor_id "
            "WHERE a.table_name = 'lost_items' AND (CAST(:i AS uuid) IS NULL OR a.row_id = :i) "
            "ORDER BY a.at DESC, a.id DESC LIMIT 200"), {"i": item_id}).mappings()  # fmt: skip
        return [dict(r) | {"after": hide(r["after"]), "before": hide(r["before"])} for r in rows]


def hide(d: dict | None) -> dict | None:
    return d and {k: v for k, v in d.items() if k != "guest_ref" and not k.endswith(("_by", "_id"))}


@router.patch("/lost-items/{item_id}/storage", status_code=204)
def move_item(item_id: uuid.UUID, body: StorageIn, me: Me = Depends(require(*VIEWERS))) -> None:
    """A valuable item: only with a reason, and out of the safe only after the person was asked (LEAVES_SAFE)."""
    with hotel_tx(me.hotel_id) as c:
        i = held_item(c, me, item_id)
        if i["valuable"] and not body.reason:
            raise fail(400, "MOVE_REASON", "Say why this valuable item moves.")
        if i["valuable"] and is_safe(i["storage_place"]) and not is_safe(body.storage_place) and not body.leaves_safe:
            raise fail(409, "LEAVES_SAFE", "This valuable item leaves the safe.")
        change(c, me, item_id, "storage_place = :storage_place", {"storage_place": body.storage_place}, "item_moved",
               {"reason": body.reason} if body.reason else {},
               before={"storage_place": i["storage_place"]}, key=f"item_moved:{item_id}:{uuid.uuid4()}")  # fmt: skip


@router.put("/lost-items/{item_id}/photos/item", status_code=201)
def upload_item_photo(item_id: uuid.UUID, raw: bytes = Body(media_type="image/jpeg"),
                      me: Me = Depends(require(*LOGGERS))) -> dict:  # fmt: skip
    """One photo of the item (a newer one replaces it). EXIF is stripped as for room photos. A cleaner may only add
    a photo to an item they logged. Never a photo of an ID: a documents item gets no photo."""
    if len(raw) > MAX_PHOTO:
        raise fail(413, "TOO_BIG", "The photo is too big.")
    with hotel_tx(me.hotel_id) as c:
        if held_item(c, me, item_id, own=True)["category"] == "documents":  # 404 before any decoding
            raise fail(409, "NO_ID_PHOTO", "Do not photograph documents such as passports or ID cards.")
    with DECODE:
        jpeg = clean(raw)
    sha = hashlib.sha256(jpeg).hexdigest()
    with hotel_tx(me.hotel_id) as c:
        held_item(c, me, item_id, own=True)
        if c.execute(text("SELECT count(*) FROM photos WHERE lost_item_id = :i"), {"i": item_id}).scalar_one() >= MAX_ITEM_PHOTOS:
            raise fail(409, "TOO_MANY_PHOTOS", "This item has enough photos.")
        pid = c.execute(text("INSERT INTO photos (hotel_id, lost_item_id, slot, sha256, created_by, updated_by) "
                             "VALUES (:h, :i, 'item', :sha, :by, :by) RETURNING id"),
                        {"h": me.hotel_id, "i": item_id, "sha": sha, "by": str(me.user_id)}).scalar_one()  # fmt: skip
        note(c, me, "lost_item.photo_added", "lost_items", item_id, {"sha256": sha})
    # The file is written only after the row is saved, so a failed save never leaves a stray file. If the write
    # itself fails the row stays without a file: the photo GET answers 404 and has_photo is true; the next upload fixes it.
    path = photo_path(pid)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(jpeg)
    os.replace(tmp, path)
    return {"slot": "item"}  # no photo id: GET /photos/{id} is open to supervisors


@router.get("/lost-items/{item_id}/photos/item")
def item_photo(item_id: uuid.UUID, me: Me = Depends(require(*DESK, "admin"))) -> FileResponse:
    with hotel_tx(me.hotel_id) as c:
        pid = c.execute(text("SELECT id FROM photos WHERE lost_item_id = :i ORDER BY created_at DESC, id DESC LIMIT 1"),
                        {"i": item_id}).scalar()  # fmt: skip
    if pid is None or not photo_path(pid).exists():
        raise fail(404, "NOT_FOUND", "Photo not found.")
    return FileResponse(photo_path(pid), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/loss-reports", status_code=201)
def report_loss(body: ReportIn, me: Me = Depends(require(*DESK))) -> dict:
    with hotel_tx(me.hotel_id) as c:
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": me.hotel_id}).scalar_one()
        if body.lost_on and body.lost_on > today:
            raise fail(400, "BAD_INPUT", "The day it was lost cannot be in the future.")
        room_exists(c, body.room_id)
        rid = c.execute(text("INSERT INTO loss_reports (hotel_id, description, category, room_id, lost_on, guest_ref, "
                             "created_by, updated_by) VALUES (:h, :description, :category, :room_id, :lost_on, :guest_ref, "
                             ":by, :by) RETURNING id"), body.model_dump() | {"h": me.hotel_id, "by": str(me.user_id)}).scalar_one()  # fmt: skip
        payload = {"report_id": str(rid), "category": body.category} | ({"room_id": body.room_id} if body.room_id else {})
        add_event(c, me.hotel_id, "loss_reported", f"loss_reported:{rid}", payload, by=str(me.user_id))
        note(c, me, "loss_report.loss_reported", "loss_reports", rid, body.model_dump(exclude={"guest_ref"}))
    return {"id": str(rid)}


@router.get("/loss-reports")
def list_reports(status: Literal["open", "matched", "closed"] = "open", me: Me = Depends(require(*DESK))) -> list[dict]:
    """The guests' loss reports, newest first, for the desk to follow up."""
    with hotel_tx(me.hotel_id) as c:
        return [dict(r) for r in c.execute(text(
            "SELECT l.id, l.description, l.category, l.room_id, r.number, l.lost_on, l.guest_ref, l.status, l.lost_item_id, "
            "l.created_at FROM loss_reports l LEFT JOIN rooms r ON r.id = l.room_id WHERE l.status = :s "
            "ORDER BY l.created_at DESC, l.id DESC LIMIT 200"), {"s": status}).mappings()]  # fmt: skip


@router.post("/loss-reports/{report_id}/close", status_code=204)
def close_report(report_id: uuid.UUID, me: Me = Depends(require(*DESK))) -> None:
    """Nothing was found (or the guest found it): the report leaves the open list. Kept for the record."""
    with hotel_tx(me.hotel_id) as c:
        rep = c.execute(text("SELECT status FROM loss_reports WHERE id = :r FOR UPDATE"), {"r": report_id}).scalar()
        if rep is None:
            raise fail(404, "NOT_FOUND", "Report not found.")
        if rep != "open":
            raise fail(409, "WRONG_STATE", f"This report is already {rep}.")
        c.execute(text("UPDATE loss_reports SET status = 'closed', updated_at = now(), updated_by = :by WHERE id = :r"),
                  {"r": report_id, "by": str(me.user_id)})  # fmt: skip
        add_event(c, me.hotel_id, "loss_closed", f"loss_closed:{report_id}", {"report_id": str(report_id)}, by=str(me.user_id))
        note(c, me, "loss_report.loss_closed", "loss_reports", report_id, {"status": "closed"}, {"status": rep})


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) >= 3 and w not in SHORT}


@router.get("/loss-reports/{report_id}/matches")
def matches(report_id: uuid.UUID, me: Me = Depends(require(*DESK))) -> list[dict]:
    """Held items of the same category, best first. Points: same room 2, found within 3 days of lost_on 1,
    1 per word in common. Items with 0 points are left out. Plain rules, no AI; a person decides."""
    with hotel_tx(me.hotel_id) as c:
        rep = c.execute(text("SELECT * FROM loss_reports WHERE id = :r"), {"r": report_id}).mappings().first()
        if rep is None:
            raise fail(404, "NOT_FOUND", "Report not found.")
        items = c.execute(text(
            "SELECT i.id, i.room_id, r.number, i.place, i.description, i.storage_place, i.valuable, "
            "(i.created_at AT TIME ZONE h.time_zone)::date AS found_on FROM lost_items i JOIN hotels h ON h.id = i.hotel_id "
            "LEFT JOIN rooms r ON r.id = i.room_id WHERE i.status = 'held' AND i.return_requested_by IS NULL AND i.category = :c"),
            {"c": rep["category"]}).mappings().all()  # fmt: skip
    want, out = words(rep["description"]), []
    for i in items:
        room = bool(rep["room_id"]) and i["room_id"] == rep["room_id"]
        near = bool(rep["lost_on"]) and abs((i["found_on"] - rep["lost_on"]).days) <= 3
        common = sorted(want & words(i["description"]))
        why = ["same room"] * room + ["found within 3 days"] * near + [f"word: {w}" for w in common]
        if why:
            out.append(dict(i) | {"score": 2 * room + near + len(common), "why": why})
    return sorted(out, key=lambda x: -x["score"])[:10]


@router.post("/lost-items/{item_id}/return-request", status_code=204)
def request_return(item_id: uuid.UUID, body: ReturnIn, me: Me = Depends(require(*DESK))) -> None:
    """Step 1 of 2: the desk checked the guest's ID. A different person approves (manager, or admin if a manager asked)."""
    if not body.id_checked:
        raise fail(400, "ID_NOT_CHECKED", "Check the guest's ID first.")
    with hotel_tx(me.hotel_id) as c:
        i = held_item(c, me, item_id)
        if i["return_requested_by"]:
            raise fail(409, "ALREADY_REQUESTED", "A return is already waiting for approval.")
        if body.report_id:  # the guest's report is matched to this item
            n = c.execute(text("UPDATE loss_reports SET status = 'matched', lost_item_id = :i, updated_at = now(), "
                               "updated_by = :by WHERE id = :r AND status = 'open'"),
                          {"i": item_id, "r": body.report_id, "by": str(me.user_id)}).rowcount  # fmt: skip
            if n != 1:
                raise fail(404, "NOT_FOUND", "Open report not found.")
            m = {"report_id": str(body.report_id), "item_id": str(item_id)}
            add_event(c, me.hotel_id, "loss_matched", f"loss_matched:{body.report_id}", m, by=str(me.user_id))
            note(c, me, "loss_report.loss_matched", "loss_reports", body.report_id, {"status": "matched"} | m)
        change(c, me, item_id, "guest_ref = :guest_ref, id_checked = :id_checked, return_requested_by = :return_requested_by, "
               "return_requested_at = now()", {"guest_ref": body.guest_ref, "id_checked": True,
               "return_requested_by": str(me.user_id)}, "return_requested", {},
               key=f"return_requested:{item_id}:{uuid.uuid4()}")  # can be asked again after a rejection  # fmt: skip


@router.post("/lost-items/{item_id}/reject-return", status_code=204)
def reject_return(item_id: uuid.UUID, me: Me = Depends(require("manager", "admin"))) -> None:
    """A wrong request (wrong guest, wrong item): clear it, the item stays held and can be asked for again."""
    with hotel_tx(me.hotel_id) as c:
        i = held_item(c, me, item_id)
        if not i["return_requested_by"]:
            raise fail(409, "NOT_REQUESTED", "No return is waiting for approval.")
        manager_only(c, me, i)
        change(c, me, item_id, "guest_ref = :guest_ref, id_checked = :id_checked, return_requested_by = :return_requested_by, "
               "return_requested_at = :return_requested_at", {"guest_ref": None, "id_checked": False,
               "return_requested_by": None, "return_requested_at": None}, "return_rejected", {},
               before={"return_requested_by": i["return_requested_by"]},
               key=f"return_rejected:{item_id}:{uuid.uuid4()}")  # fmt: skip
        # A wrong match: the guest's report goes back on the open list.
        for (rid,) in c.execute(text("UPDATE loss_reports SET status = 'open', lost_item_id = NULL, updated_at = now(), "
                                     "updated_by = :by WHERE lost_item_id = :i AND status = 'matched' RETURNING id"),
                                {"i": item_id, "by": str(me.user_id)}):  # fmt: skip
            m = {"report_id": str(rid), "item_id": str(item_id)}
            add_event(c, me.hotel_id, "loss_reopened", f"loss_reopened:{rid}:{uuid.uuid4()}", m, by=str(me.user_id))
            note(c, me, "loss_report.loss_reopened", "loss_reports", rid, {"status": "open"} | m)


def manager_only(c, me: Me, i) -> None:
    """The admin decides only on a manager's own request (a hotel with one manager); the manager decides the rest."""
    if me.role == "admin":
        asker = c.execute(text("SELECT r.name FROM users u JOIN roles r ON r.id = u.role_id WHERE u.id::text = :u"),
                          {"u": i["return_requested_by"]}).scalar()  # fmt: skip
        if asker != "manager":
            raise fail(403, "FORBIDDEN", "The manager decides on this return.")


@router.post("/lost-items/{item_id}/approve-return", status_code=204)
def approve_return(item_id: uuid.UUID, me: Me = Depends(require("manager", "admin"))) -> None:
    """Step 2 of 2: the item goes back to the guest. Never the same person who asked (the database refuses it too)."""
    with hotel_tx(me.hotel_id) as c:
        i = held_item(c, me, item_id)
        if not (i["return_requested_by"] and i["id_checked"]):
            raise fail(409, "NOT_REQUESTED", "The front desk must check the ID and ask first.")
        if i["return_requested_by"] == str(me.user_id):
            raise fail(409, "SAME_PERSON", "Another person must approve your request.")
        manager_only(c, me, i)
        change(c, me, item_id, "status = :status, return_approved_by = :return_approved_by, return_approved_at = now(), "
               "returned_at = now()", {"status": "returned", "return_approved_by": str(me.user_id)}, "item_returned", {})  # fmt: skip


@router.post("/lost-items/{item_id}/dispose", status_code=204)
def dispose(item_id: uuid.UUID, body: DisposeIn, me: Me = Depends(require("manager"))) -> None:
    """Only after hold_until (the database refuses it too), and not while a return waits for approval."""
    with hotel_tx(me.hotel_id) as c:
        i = held_item(c, me, item_id)
        if i["return_requested_by"]:
            raise fail(409, "RETURN_WAITING", "A return is waiting for approval.")
        early, local = c.execute(text("SELECT now() < :u, (CAST(:u AS timestamptz) AT TIME ZONE time_zone)::date "
                                      "FROM hotels WHERE id = :h"), {"u": i["hold_until"], "h": me.hotel_id}).one()  # fmt: skip
        if early:
            raise fail(409, "TOO_EARLY", f"Keep this item until {local:%Y-%m-%d}.")
        change(c, me, item_id, "status = :status, disposed_by = :disposed_by, disposed_at = now()",
               {"status": "disposed", "disposed_by": str(me.user_id)}, "item_disposed", {"reason": body.reason})  # fmt: skip
