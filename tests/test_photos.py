"""AI photo check: upload (EXIF gone, bad files refused), R2 photos, and agent #3 advice only. Fake AI only.

No test spends money: fake mode makes no AI call, and the live-mode test runs a stand-in script, not `claude`.
"""

import importlib.util
import json
import os
import sys
import uuid
from io import BytesIO

from PIL import Image
from sqlalchemy import text

from api.photos import MAX_PHOTO
from db.jobs import add_job, run_one
from db.photos import SLOTS, photo_path
from tests.conftest import owner
from tests.test_auth import client, hotel, login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_readiness_rules import ALL_ON, add_rules
from tests.test_tasks_api import API, MUST, checkout, cleaner, h, other_hotel, task_status, work  # noqa: F401 (fixture)
from worker import ai_gateway
from worker.agents import a03_inspection


COLOURS = dict(zip(SLOTS, ("white", "red", "green", "blue", "yellow")))  # a different photo per slot (SAME_PHOTO)


def jpeg(size=(2000, 1500), colour="white") -> bytes:
    """A fake phone photo with EXIF (phone make and a GPS block) and a JPEG comment."""
    exif = Image.Exif()
    exif[0x010F] = "FakePhone"  # Make
    exif[0x8825] = {1: "N"}  # GPS info
    out = BytesIO()
    Image.new("RGB", size, colour).save(out, "JPEG", exif=exif.tobytes(), comment=b"SECRETNOTE")
    return out.getvalue()


def put(cl, tid, slot, raw):
    return cl.put(f"{API}/tasks/{tid}/photos/{slot}", content=raw, headers={"Content-Type": "image/jpeg"})


def started(h, room="102"):
    """Checkout, then the cleaner presses Start. Returns (cleaner client, task id)."""
    checkout(h, room)
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    assert me.post(f"{API}/tasks/{tid}/start").status_code == 204
    return me, tid


def all_photos(me, tid):
    for s in SLOTS:
        assert put(me, tid, s, jpeg(colour=COLOURS[s])).status_code == 201


def finish(me, tid):
    return me.post(f"{API}/tasks/{tid}/finish", json={"done": MUST, "restocked": True})


def ai_on(h):
    with owner().begin() as c:
        c.execute(text("UPDATE hotels SET inspection_mode = 'ai' WHERE id = :h"), {"h": h["id"]})


def photo_check():
    return run_one({"photo.check": a03_inspection.run}, ["photo.check"])


def rows(sql, h):
    with owner().connect() as c:
        return c.execute(text(sql), {"h": h["id"]}).all()


AGENT3 = "SELECT status, output FROM agent_runs WHERE hotel_id = :h AND agent_name = 'agent:#3'"
CALLS = "SELECT mode, status, error FROM ai_calls WHERE hotel_id = :h"


def test_upload_strips_exif_and_refuses_bad_files(h):
    checkout(h, "102")
    me = cleaner(h)
    tid = me.get(f"{API}/tasks/mine").json()[0]["id"]
    assert put(me, tid, "bed", jpeg()).json()["code"] == "WRONG_STEP"  # Start first
    me.post(f"{API}/tasks/{tid}/start")

    assert put(me, tid, "ceiling", jpeg()).status_code == 404  # unknown slot
    assert put(me, tid, "bed", b"not a photo").json()["code"] == "BAD_PHOTO"
    assert put(me, tid, "bed", b"\xff\xd8\xff" + b"0" * 100).status_code == 415  # looks like a JPEG, is not
    assert put(me, tid, "bed", b"\xff\xd8\xff" + b"0" * MAX_PHOTO).status_code == 413
    for mp in ((10_000, 7_000), (6_000, 5_000)):  # tiny files, 70 MP and 30 MP once opened (PNG cap 25 MP)
        bomb = BytesIO()
        Image.new("1", mp).save(bomb, "PNG")
        assert put(me, tid, "bed", bomb.getvalue()).status_code == 415
    assert put(me, str(uuid.uuid4()), "bed", jpeg()).status_code == 404  # not my task
    assert put(me, str(uuid.uuid4()), "bed", b"not a photo").status_code == 404  # checked before any decoding
    assert put(login(h["supervisor"]), tid, "bed", jpeg()).status_code == 403  # cleaners only

    r = put(me, tid, "bed", jpeg())
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    with Image.open(photo_path(pid)) as im:
        assert im.format == "JPEG" and max(im.size) == 1000
        assert not im.getexif() and "exif" not in im.info  # no phone make, no GPS
    assert b"SECRETNOTE" not in photo_path(pid).read_bytes()  # no JPEG comment either
    one = me.get(f"{API}/tasks/{tid}").json()
    assert (one["photos"], one["photos_needed"]) == ({"bed": pid}, False)

    sup = login(h["supervisor"])
    got = sup.get(f"{API}/photos/{pid}")
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    assert got.headers["cache-control"] == "no-store"
    assert got.content == photo_path(pid).read_bytes()
    for cl in (me, login(h["front_desk"])):
        assert cl.get(f"{API}/photos/{pid}").status_code == 403
    assert login(other_hotel()["supervisor"]).get(f"{API}/photos/{pid}").status_code == 404  # hotel wall
    assert sup.get(f"{API}/photos/{uuid.uuid4()}").status_code == 404


def test_r2_on_finish_needs_every_photo_then_pass_makes_ready(h):
    with owner().begin() as c:
        add_rules(c, h["id"], 2, ALL_ON)
    me, tid = started(h)
    assert me.get(f"{API}/tasks/{tid}").json()["photos_needed"] is True
    assert finish(me, tid).json()["code"] == "PHOTOS_MISSING"
    for s in SLOTS[:-1]:
        put(me, tid, s, jpeg(colour=COLOURS[s]))
    assert finish(me, tid).json()["code"] == "PHOTOS_MISSING"  # one still missing
    put(me, tid, SLOTS[-1], jpeg(colour=COLOURS[SLOTS[-1]]))
    assert finish(me, tid).status_code == 204
    work()
    assert task_status(h, "102") == "not_ready"  # waiting for a person (R3)
    sup = login(h["supervisor"])
    assert set(sup.get(f"{API}/inspections").json()[0]["photos"]) == set(SLOTS)
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"


def test_ai_pass_alone_never_makes_a_room_ready(h):
    ai_on(h)
    me, tid = started(h)
    all_photos(me, tid)
    assert finish(me, tid).status_code == 204
    assert photo_check()
    work()
    [(status, out)] = rows(AGENT3, h)
    assert (status, out["outcome"], out["verdict"]) == ("ok", "checked", "PASS")
    assert len(out["checks"]) == 6
    assert rows(CALLS, h) == [("fake", "ok", None)]
    assert rows("SELECT 1 FROM events_outbox WHERE hotel_id = :h AND event_name LIKE 'inspection%'", h) == []
    assert task_status(h, "102") == "not_ready"  # only a person's Pass counts
    sup = login(h["supervisor"])
    assert sup.get(f"{API}/inspections").json()[0]["ai"]["verdict"] == "PASS"
    assert sup.post(f"{API}/tasks/{tid}/pass").status_code == 204
    work()
    assert task_status(h, "102") == "ready"


def test_ai_fail_needs_a_reason_to_pass(h, monkeypatch):
    real = a03_inspection.fake_answer

    def bad_bed(photos):
        a = real(photos)
        a["checks"][0] |= {"result": "FAIL", "reason": "problem", "evidence_photo_ids": [photos["bed"], "made-up-id"],
                           "explanation": "Sheet not tucked.", "corrective_action": "Tuck the sheet."}  # fmt: skip
        return a

    monkeypatch.setattr(a03_inspection, "fake_answer", bad_bed)
    ai_on(h)
    me, tid = started(h)
    all_photos(me, tid)
    finish(me, tid)
    photo_check()
    work()
    [(status, out)] = rows(AGENT3, h)
    assert (status, out["verdict"]) == ("needs_review", "FAIL")
    bed = out["checks"][0]
    assert bed["checklist_item"] == "bed" and "made-up-id" not in bed["evidence_photo_ids"]  # only photos sent
    sup = login(h["supervisor"])
    assert sup.post(f"{API}/tasks/{tid}/pass").json()["code"] == "REASON_NEEDED"
    assert sup.post(f"{API}/tasks/{tid}/pass", json={"reason": "  "}).json()["code"] == "REASON_NEEDED"
    assert sup.post(f"{API}/tasks/{tid}/pass", json={"reason": "Checked in person, sheet is fine"}).status_code == 204
    [(payload,)] = rows("SELECT payload FROM events_outbox WHERE hotel_id = :h AND event_name = 'inspection_passed'", h)
    assert payload["reason"] == "Checked in person, sheet is fine"
    work()
    assert task_status(h, "102") == "ready"


def test_ai_error_never_blocks_a_pass(h, monkeypatch):
    monkeypatch.setattr(a03_inspection, "fake_answer", lambda photos: {"checks": "nonsense"})
    ai_on(h)
    me, tid = started(h)
    all_photos(me, tid)
    finish(me, tid)
    photo_check()
    work()
    assert rows(CALLS, h) == [("fake", "error", "ValidationError")]
    [(status, out)] = rows(AGENT3, h)
    assert (status, out["outcome"]) == ("error", "ai_error")
    assert login(h["supervisor"]).post(f"{API}/tasks/{tid}/pass").status_code == 204  # no reason needed
    work()
    assert task_status(h, "102") == "ready"


def test_missing_photo_makes_no_ai_call(h):
    ai_on(h)  # R2 off: Finish works without photos
    me, tid = started(h)
    put(me, tid, "bed", jpeg())
    finish(me, tid)
    photo_check()
    [(status, out)] = rows(AGENT3, h)
    assert (status, out["outcome"], out["missing"]) == ("needs_review", "missing_photo", list(SLOTS[1:]))
    assert rows(CALLS, h) == []


def test_gateway_fake_mode_and_answer_checks(hotel, monkeypatch):  # noqa: F811
    assert importlib.util.find_spec("anthropic") is None  # owner's choice: the claude command, no SDK
    monkeypatch.delenv("HK_AI_MODE", raising=False)
    monkeypatch.setattr(ai_gateway.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no call")))
    good = {"checks": [{"checklist_item": "bed", "result": "PASS", "reason": "ok", "evidence_photo_ids": [],
                        "explanation": "ok", "extra": "ignored"}]}  # fmt: skip
    assert ai_gateway.call(hotel["id"], "agent:#3", "p", [], a03_inspection.Answer, good).checks[0].result == "PASS"
    assert ai_gateway.call(hotel["id"], "agent:#3", "p", [], a03_inspection.Answer, {"checks": []}) is None
    assert rows(CALLS, hotel) == [("fake", "ok", None), ("fake", "error", "ValidationError")]


def test_gateway_live_mode_reads_the_claude_result(hotel, monkeypatch, tmp_path):  # noqa: F811
    """A stand-in for `claude -p`: checks what it gets and prints a stream-json result. No real AI call."""
    fake = tmp_path / "claude"
    fake.write_text(f"#!{sys.executable}\n" + """import json, os, sys
args, msg = sys.argv[1:], json.loads(sys.stdin.readline())
assert args[args.index("--tools") + 1] == "" and "--no-session-persistence" in args and "--json-schema" in args
assert "--safe-mode" in args and "PGPASSWORD" not in os.environ and "HK_AI_MODE" not in os.environ  # kept apart
assert [b["type"] for b in msg["message"]["content"]] == ["text", "image"]
print(json.dumps({"type": "system"}))
print(json.dumps({"type": "result", "is_error": False, "total_cost_usd": 0.01, "usage": {"input_tokens": 2, "cache_creation_input_tokens": 4466, "cache_read_input_tokens": 5, "output_tokens": 3},
                  "structured_output": {"checks": [{"checklist_item": "bed", "result": "PASS", "reason": "ok",
                  "evidence_photo_ids": [], "explanation": "ok"}]}}))
""")  # fmt: skip
    fake.chmod(0o700)
    monkeypatch.setenv("HK_AI_MODE", "live")
    monkeypatch.setenv("HK_AI_CLAUDE_CMD", str(fake))
    assert ai_gateway.call(hotel["id"], "agent:#3", "p", [jpeg()], a03_inspection.Answer, {}) is not None
    assert rows("SELECT mode, status, tokens_in, tokens_out FROM ai_calls WHERE hotel_id = :h", hotel) == [("live", "ok", 4473, 3)]


def test_verdict_and_job_kinds(hotel):  # noqa: F811
    v = a03_inspection.verdict
    assert (v(["PASS", "PASS"]), v(["PASS", "UNVERIFIABLE"]), v(["UNVERIFIABLE", "FAIL"])) == ("PASS", "UNVERIFIABLE", "FAIL")
    with owner().begin() as c:
        add_job(c, hotel["id"], "event.route", {}, by="test")
    assert run_one({}, ["photo.check"]) is False  # the photo loop never takes a routing job
    assert run_one({}) is True  # the other loop does (no handler here: it ends as failed)
    assert os.environ["HK_PHOTO_DIR"] != "/data/photos"


def test_mpo_photo_is_taken(h):
    """Some phones save an MPO (a JPEG with a second picture inside)."""
    me, tid = started(h)
    out = BytesIO()
    Image.new("RGB", (800, 600), "white").save(out, "MPO", save_all=True, append_images=[Image.new("RGB", (800, 600))])
    assert put(me, tid, "bed", out.getvalue()).status_code == 201


def test_same_photo_twice_and_too_many_photos(h, monkeypatch):
    me, tid = started(h)
    assert put(me, tid, "bed", jpeg()).status_code == 201
    assert put(me, tid, "floor", jpeg()).json()["code"] == "SAME_PHOTO"  # one picture for two slots
    assert put(me, tid, "bed", jpeg()).status_code == 201  # a retake of the same slot is fine
    monkeypatch.setattr("api.photos.MAX_PER_ROUND", 3)
    assert put(me, tid, "floor", jpeg(colour="red")).status_code == 201
    assert put(me, tid, "mirror", jpeg(colour="blue")).json()["code"] == "TOO_MANY_PHOTOS"


def test_repeated_item_keeps_the_worst_result(h, monkeypatch):
    real = a03_inspection.fake_answer

    def fail_then_pass(photos):
        a = real(photos)
        a["checks"][0] |= {"result": "FAIL", "reason": "problem"}  # bed FAIL ...
        a["checks"].append(real(photos)["checks"][0])  # ... then bed PASS again
        return a

    monkeypatch.setattr(a03_inspection, "fake_answer", fail_then_pass)
    ai_on(h)
    me, tid = started(h)
    all_photos(me, tid)
    finish(me, tid)
    photo_check()
    [(status, out)] = rows(AGENT3, h)
    assert (status, out["verdict"], out["checks"][0]["result"]) == ("needs_review", "FAIL", "FAIL")


def test_second_job_for_one_finish_makes_no_second_ai_call(h):
    ai_on(h)
    me, tid = started(h)
    all_photos(me, tid)
    finish(me, tid)
    with owner().begin() as c:
        add_job(c, h["id"], "photo.check", {"task_id": tid}, by="test")
    assert photo_check() and photo_check()
    assert len(rows(CALLS, h)) == 1 and len(rows(AGENT3, h)) == 1


def test_ai_cost_is_logged_even_if_the_job_fails(hotel):  # noqa: F811
    def boom(c, hotel_id, payload):
        ai_gateway.call(hotel_id, "agent:#3", "p", [], a03_inspection.Answer, {"checks": []})
        raise RuntimeError("after the AI call")

    with owner().begin() as c:
        add_job(c, hotel["id"], "photo.check", {}, by="test")
    assert run_one({"photo.check": boom}, ["photo.check"])
    assert rows(CALLS, hotel) == [("fake", "error", "ValidationError")]
    assert rows("SELECT status FROM jobs WHERE hotel_id = :h", hotel) == [("failed",)]
