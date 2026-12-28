"""AI photo check: the cleaner uploads one photo per slot; a supervisor or manager can view it.

Every photo is decoded and saved again as a small JPEG with Pillow: no EXIF (GPS, phone model, time) is kept,
and a file that only looks like a photo is refused. The file name is the row id, never the uploaded name.
"""

import hashlib
import os
import threading
import uuid
from io import BytesIO

from fastapi import APIRouter, Body, Depends
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from sqlalchemy import text

from api.auth import Me, fail, require
from api.tasks import INSPECTORS, my_task
from db import hotel_tx
from db.photos import ROUND, SLOTS, photo_path

router = APIRouter(prefix="/api/v1")

MAX_PHOTO = 5 * 1024 * 1024  # a phone JPEG is 2-4 MB
LONG_SIDE = 1000  # enough for a person and the AI to see a stain; keeps AI cost low
Image.MAX_IMAGE_PIXELS = 60_000_000  # a 50 MP phone photo fits; bigger (a "pixel bomb") is refused below
MAX_PIXELS = {"JPEG": 60_000_000, "MPO": 60_000_000, "PNG": 25_000_000, "WEBP": 25_000_000}  # JPEG decodes small (draft)
MAGIC = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")  # JPEG (and MPO, the JPEG some phones make), PNG
MAX_PER_ROUND = 20  # photos one task may upload per round (5 slots + retakes); stops filling the disk
DECODE = threading.BoundedSemaphore(2)  # at most 2 photos decoded at once (a big PNG can need ~750 MB)
# ponytail: per API process; a shared limit (or a decode worker) if the API runs as several processes


def clean(raw: bytes) -> bytes:
    """A small JPEG with no EXIF, or 415 BAD_PHOTO."""
    webp = raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
    if not (raw.startswith(MAGIC) or webp):
        raise fail(415, "BAD_PHOTO", "Send a photo (JPEG, PNG or WebP).")
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.width * im.height > MAX_PIXELS.get(im.format, 0):  # unknown format = 0 = refused
                raise ValueError(im.format)  # Pillow itself only warns up to 2x the limit: a 12 KB file can need 600 MB
            im.draft("RGB", (LONG_SIDE * 2, LONG_SIDE * 2))  # JPEG: decode at a smaller size, less memory
            small = ImageOps.exif_transpose(im).convert("RGB")  # keep it upright, then the EXIF is gone
            small.thumbnail((LONG_SIDE, LONG_SIDE))
            small.info.clear()  # a JPEG comment or colour profile would be written again otherwise
            out = BytesIO()
            small.save(out, "JPEG", quality=85)  # no exif= argument: nothing of the old metadata is written
            return out.getvalue()
    except Exception:  # broken file, pixel bomb, odd format: all the same answer, never the details
        raise fail(415, "BAD_PHOTO", "This photo cannot be read. Take it again.") from None


@router.put("/tasks/{task_id}/photos/{slot}", status_code=201)
def upload(task_id: uuid.UUID, slot: str, raw: bytes = Body(media_type="image/jpeg"),
           me: Me = Depends(require("staff"))) -> dict:  # fmt: skip
    """One photo for one slot of the cleaner's own room, while cleaning. A second photo for the same slot replaces it."""
    if slot not in SLOTS:
        raise fail(404, "NOT_FOUND", "Unknown photo slot.")
    if len(raw) > MAX_PHOTO:  # the guard checks Content-Length; this also catches a body sent without one
        raise fail(413, "TOO_BIG", "The photo is too big.")
    with hotel_tx(me.hotel_id) as c:
        cleaning(c, me, task_id)  # someone else's task: 404 before any decoding
    with DECODE:
        jpeg = clean(raw)  # outside the lock: decoding takes a moment
    sha = hashlib.sha256(jpeg).hexdigest()
    with hotel_tx(me.hotel_id) as c:
        t = cleaning(c, me, task_id)  # again: the task may have changed while decoding
        args = {"h": me.hotel_id, "t": str(t["id"]), "s": slot, "sha": sha}
        if c.execute(text(f"SELECT count(*) FROM photos p WHERE {ROUND}"), args).scalar_one() >= MAX_PER_ROUND:
            raise fail(409, "TOO_MANY_PHOTOS", "Too many photos for this room. Ask your supervisor.")
        if c.execute(text(f"SELECT 1 FROM photos p WHERE {ROUND} AND p.sha256 = :sha AND p.slot <> :s"), args).first():
            raise fail(409, "SAME_PHOTO", "This is the same photo as another one. Take a new photo.")
        pid = c.execute(text("INSERT INTO photos (hotel_id, task_id, slot, sha256, created_by, updated_by) "
                             "VALUES (:h, :t, :s, :sha, :by, :by) RETURNING id"),
                        args | {"t": t["id"], "by": str(me.user_id)}).scalar_one()  # fmt: skip
        path = photo_path(pid)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(jpeg)  # a failed write rolls the row back; a failed commit leaves an unused file (harmless)
        os.replace(tmp, path)
    return {"id": str(pid), "slot": slot}


def cleaning(c, me: Me, task_id):
    """The cleaner's own task (locked) while it is being cleaned, else 404 / 409."""
    t = my_task(c, me, task_id)
    if t["status"] != "cleaning":
        raise fail(409, "WRONG_STEP", "Press Start first.")
    return t


@router.get("/photos/{photo_id}")
def photo(photo_id: uuid.UUID, me: Me = Depends(require(*INSPECTORS))) -> FileResponse:
    """The photo, for a supervisor or manager of the same hotel. Another hotel's photo is 404 (hotel wall)."""
    with hotel_tx(me.hotel_id) as c:
        found = c.execute(text("SELECT 1 FROM photos WHERE id = :p AND lost_item_id IS NULL"), {"p": photo_id}).first()
    path = photo_path(photo_id)
    if not found or not path.exists():
        raise fail(404, "NOT_FOUND", "Photo not found.")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})  # not kept on a shared PC
