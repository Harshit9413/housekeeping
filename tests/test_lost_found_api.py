"""Lost & Found API on real PostgreSQL: log, list, move, photo, loss report + matching, return (ID check + two
people), dispose (manager, after the holding time). Every route: allowed roles work, others 403, other hotel 404.
Fake data only."""

import uuid

from PIL import Image
from sqlalchemy import text

from db.photos import photo_path
from tests.conftest import owner
from tests.test_admin import other_admin
from tests.test_auth import client, hotel, login, pin_login  # noqa: F401 (fixture)
from tests.test_photos import jpeg
from tests.test_tasks_api import API, cleaner, h, other_hotel  # noqa: F401 (fixture)

ITEM = {"description": "Black phone charger", "category": "electronics"}


def as_(h, role):
    if role in ("staff", "maintenance"):
        cl = client()
        assert pin_login(cl, h[role]).status_code == 200
        return cl
    return login(h[role])


def new_item(h, role="front_desk", **extra):
    r = as_(h, role).post(f"{API}/lost-items", json=ITEM | {"room_id": str(h["101"])} | extra)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def events(h, name):
    with owner().connect() as c:
        return [r[0] for r in c.execute(text("SELECT payload FROM events_outbox WHERE hotel_id = :h AND event_name = :n "
                                             "ORDER BY created_at"), {"h": h["id"], "n": name})]  # fmt: skip


def audits(item_id):
    with owner().connect() as c:
        return [tuple(r) for r in c.execute(text("SELECT action, before, after FROM audit_log WHERE row_id = :i "
                                                 "ORDER BY at, id"), {"i": item_id})]  # fmt: skip


def held_days(item_id):
    with owner().connect() as c:
        return c.execute(text("SELECT round(extract(epoch FROM hold_until - created_at) / 86400) FROM lost_items "
                              "WHERE id = :i"), {"i": item_id}).scalar_one()  # fmt: skip


def test_log_list_move_roles_and_walls(h):
    staff = as_(h, "staff")
    iid = new_item(h, "staff", storage_place="Shelf A")
    assert held_days(iid) == 30 and held_days(new_item(h, valuable=True)) == 90
    for role in ("supervisor", "manager"):
        new_item(h, role)
    assert as_(h, "maintenance").post(f"{API}/lost-items", json=ITEM | {"place": "lobby"}).status_code == 403
    assert staff.post(f"{API}/lost-items", json=ITEM).json()["code"] == "BAD_INPUT"  # no room and no place
    assert staff.post(f"{API}/lost-items", json=ITEM | {"room_id": str(uuid.uuid4())}).status_code == 404
    assert staff.post(f"{API}/lost-items", json=ITEM | {"place": "lobby", "category": "car"}).status_code == 400

    for role in ("staff", "maintenance"):  # cleaners log items, they do not browse them
        assert as_(h, role).get(f"{API}/lost-items").status_code == 403
    desk = as_(h, "front_desk").get(f"{API}/lost-items").json()
    sup = as_(h, "supervisor").get(f"{API}/lost-items").json()
    assert len(desk) == len(sup) == 4 and "guest_ref" in desk[0] and "guest_ref" not in sup[0]
    assert {x["number"] for x in desk} == {"101"} and not any(x["has_photo"] for x in desk)
    assert as_(h, "front_desk").get(f"{API}/lost-items?past_hold=true").json() == []
    adm = as_(h, "admin").get(f"{API}/lost-items").json()  # the admin views records, without the booking reference
    assert len(adm) == 4 and "guest_ref" not in adm[0]

    sup = as_(h, "supervisor")
    assert sup.patch(f"{API}/lost-items/{iid}/storage", json={"storage_place": "Safe 2"}).status_code == 204
    assert staff.patch(f"{API}/lost-items/{iid}/storage", json={"storage_place": "x"}).status_code == 403
    assert [x["storage_place"] for x in as_(h, "manager").get(f"{API}/lost-items").json() if x["id"] == iid] == ["Safe 2"]
    assert [(a, b) for a, b, _ in audits(iid)] == [("lost_item.item_found", None),
                                                   ("lost_item.item_moved", {"storage_place": "Shelf A"})]  # fmt: skip
    assert events(h, "item_found")[0] == {"item_id": iid, "room_id": str(h["101"]), "category": "electronics", "valuable": False}
    assert events(h, "item_moved") == [{"item_id": iid}]

    other = login(other_hotel()["manager"])  # hotel wall
    assert other.get(f"{API}/lost-items").json() == []
    assert other.patch(f"{API}/lost-items/{iid}/storage", json={"storage_place": "x"}).status_code == 404
    assert other.post(f"{API}/lost-items", json=ITEM | {"room_id": str(h["101"])}).status_code == 404


def test_return_needs_id_check_and_two_people(h):
    iid, desk, mgr = new_item(h), as_(h, "front_desk"), as_(h, "manager")
    ask = {"guest_ref": "BK-1001", "id_checked": True}
    url = f"{API}/lost-items/{iid}"
    assert mgr.post(f"{url}/approve-return").json()["code"] == "NOT_REQUESTED"
    assert desk.post(f"{url}/return-request", json=ask | {"id_checked": False}).json()["code"] == "ID_NOT_CHECKED"
    assert desk.post(f"{url}/return-request", json=ask | {"id_image": "aGVsbG8="}).json()["code"] == "BAD_INPUT"  # never stored
    for bad in ("John Smith", "a@b.com", "+44 7700 900123", "x" * 51, ""):  # a booking reference only, never a name or phone
        assert desk.post(f"{url}/return-request", json=ask | {"guest_ref": bad}).json()["code"] == "BAD_INPUT"
    assert as_(h, "supervisor").post(f"{url}/return-request", json=ask).status_code == 403
    assert login(other_hotel()["manager"]).post(f"{url}/return-request", json=ask).status_code == 404
    assert desk.post(f"{url}/return-request", json=ask).status_code == 204
    assert desk.post(f"{url}/return-request", json=ask).json()["code"] == "ALREADY_REQUESTED"
    for role in ("front_desk", "supervisor"):
        assert as_(h, role).post(f"{url}/reject-return").status_code == 403
    assert login(other_hotel()["manager"]).post(f"{url}/reject-return").status_code == 404
    assert mgr.post(f"{url}/reject-return").status_code == 204  # wrong guest: cleared, the item stays held
    assert mgr.post(f"{url}/reject-return").json()["code"] == "NOT_REQUESTED"
    assert mgr.post(f"{url}/approve-return").json()["code"] == "NOT_REQUESTED"
    assert audits(iid)[-1][0] == "lost_item.return_rejected" and "BK-1001" not in str(audits(iid))  # audit log: never a booking ref
    assert desk.post(f"{url}/return-request", json=ask).status_code == 204  # asked again: a second event, not skipped
    assert len(events(h, "return_requested")) == 2 and events(h, "return_rejected") == [{"item_id": iid}]
    for role in ("front_desk", "supervisor"):
        assert as_(h, role).post(f"{url}/approve-return").status_code == 403
    assert as_(h, "admin").post(f"{url}/approve-return").status_code == 403  # a front-desk request: the manager approves
    assert as_(h, "admin").post(f"{url}/reject-return").status_code == 403  # and rejects
    assert login(other_hotel()["manager"]).post(f"{url}/approve-return").status_code == 404
    assert mgr.post(f"{url}/dispose", json={"reason": "donated"}).json()["code"] == "RETURN_WAITING"
    assert mgr.post(f"{url}/approve-return").status_code == 204
    assert mgr.post(f"{url}/approve-return").json()["code"] == "WRONG_STATE"
    assert mgr.post(f"{url}/reject-return").json()["code"] == "WRONG_STATE"
    with owner().connect() as c:
        row = c.execute(text("SELECT * FROM lost_items WHERE id = :i"), {"i": iid}).mappings().one()
    assert (row["status"], row["guest_ref"], row["id_checked"]) == ("returned", "BK-1001", True)
    assert (row["return_requested_by"], row["return_approved_by"]) == (str(h["front_desk"]), str(h["manager"]))
    assert [a for a, *_ in audits(iid)][-2:] == ["lost_item.return_requested", "lost_item.item_returned"]
    assert events(h, "item_returned") == [{"item_id": iid}]

    own = new_item(h)  # the manager asks: never approves it, another person (the admin) may approve or reject
    assert mgr.post(f"{API}/lost-items/{own}/return-request", json=ask).status_code == 204
    assert mgr.post(f"{API}/lost-items/{own}/approve-return").json()["code"] == "SAME_PERSON"
    flags = lambda cl: [(x["asked_by_me"], x["asked_by_manager"]) for x in cl.get(f"{API}/lost-items").json() if x["id"] == own]  # noqa: E731
    assert flags(mgr) == [(True, True)] and flags(desk) == [(False, True)] and flags(as_(h, "admin")) == [(False, True)]
    assert "return_requested_by" not in desk.get(f"{API}/lost-items").json()[0]  # no user ids on screen
    adm = as_(h, "admin")
    assert adm.post(f"{API}/lost-items/{own}/reject-return").status_code == 204
    assert mgr.post(f"{API}/lost-items/{own}/return-request", json=ask).status_code == 204
    assert adm.post(f"{API}/lost-items/{own}/approve-return").status_code == 204
    assert adm.post(f"{API}/lost-items/{own}/approve-return").json()["code"] == "WRONG_STATE"


def test_given_back_shows_who_asked_and_who_approved(h):
    iid, desk, mgr = new_item(h), as_(h, "front_desk"), as_(h, "manager")
    url = f"{API}/lost-items/{iid}"
    seen = lambda cl: next(x for x in cl.get(f"{API}/lost-items").json() if x["id"] == iid)  # noqa: E731
    assert (seen(mgr)["return_requested_name"], seen(mgr)["return_approved_name"], seen(mgr)["returned_at"]) == (None, None, None)
    assert desk.post(f"{url}/return-request", json={"guest_ref": "BK-1001", "id_checked": True}).status_code == 204
    assert mgr.post(f"{url}/approve-return").status_code == 204
    with owner().connect() as c:
        names = dict(c.execute(text("SELECT id, display_name FROM users WHERE hotel_id = :h"), {"h": h["id"]}).all())
    for cl in (desk, mgr, as_(h, "supervisor"), as_(h, "admin")):
        i = seen(cl)
        assert i["returned_at"] and (i["return_requested_name"], i["return_approved_name"]) == (names[h["front_desk"]], names[h["manager"]])
        assert "return_requested_by" not in i and "return_approved_by" not in i  # names, never user ids
    assert seen(desk)["guest_ref"] == seen(mgr)["guest_ref"] == "BK-1001"
    assert "guest_ref" not in seen(as_(h, "supervisor")) and "guest_ref" not in seen(as_(h, "admin"))  # the guest side only
    before = seen(mgr)
    assert desk.post(f"{url}/return-request", json={"guest_ref": "BK-9999", "id_checked": True}).json()["code"] == "WRONG_STATE"
    assert mgr.patch(f"{url}/storage", json={"storage_place": "Shelf 9"}).json()["code"] == "WRONG_STATE"
    assert seen(mgr) == before  # nothing can be edited any more
    with owner().begin() as c:  # an old item: the people are not known, and nobody is guessed
        c.execute(text("UPDATE lost_items SET guest_ref = NULL, return_requested_by = 'old', return_approved_by = 'older' WHERE id = :i"), {"i": iid})
    i = seen(mgr)
    assert (i["guest_ref"], i["return_requested_name"], i["return_approved_name"]) == (None, None, None)


def test_dispose_only_by_manager_after_hold(h):
    iid, mgr = new_item(h), as_(h, "manager")
    url = f"{API}/lost-items/{iid}/dispose"
    assert mgr.post(url, json={"reason": "donated"}).json()["code"] == "TOO_EARLY"
    with owner().begin() as c:  # 31 days later
        c.execute(text("UPDATE lost_items SET created_at = now() - interval '31 days', hold_until = now() - interval '1 day' "
                       "WHERE id = :i"), {"i": iid})  # fmt: skip
    assert [x["id"] for x in mgr.get(f"{API}/lost-items?past_hold=true&status=held").json()] == [iid]
    for role in ("front_desk", "supervisor", "admin", "staff"):
        assert as_(h, role).post(url, json={"reason": "donated"}).status_code == 403
    assert login(other_hotel()["manager"]).post(url, json={"reason": "donated"}).status_code == 404
    assert mgr.post(url, json={"reason": "sold"}).status_code == 400
    assert mgr.post(url, json={"reason": "donated"}).status_code == 204
    assert mgr.post(url, json={"reason": "destroyed"}).json()["code"] == "WRONG_STATE"
    assert events(h, "item_disposed") == [{"item_id": iid, "reason": "donated"}]
    assert audits(iid)[-1][0] == "lost_item.item_disposed" and audits(iid)[-1][2]["reason"] == "donated"


def test_valuable_is_held_at_least_as_long_as_normal(h):
    with owner().begin() as c:
        c.execute(text("UPDATE hotels SET lost_item_hold_days = 120 WHERE id = :h"), {"h": h["id"]})
    assert held_days(new_item(h)) == 120 and held_days(new_item(h, valuable=True)) == 120


def test_loss_report_matches_the_right_item_first(h):
    best = new_item(h, description="Black phone charger, USB-C")
    near = new_item(h, description="Silver laptop", room_id=str(h["102"]))
    new_item(h, description="Black charger cable", category="clothing")  # other category: never a match
    rep = {"description": "Lost my black charger", "category": "electronics", "room_id": str(h["101"]),
           "lost_on": "2026-01-01", "guest_ref": "BK-1"}  # fmt: skip
    desk = as_(h, "front_desk")
    with owner().connect() as c:
        rep["lost_on"] = str(c.execute(text("SELECT (now() AT TIME ZONE 'Asia/Kolkata')::date")).scalar_one())
    for role in ("staff", "supervisor"):
        assert as_(h, role).post(f"{API}/loss-reports", json=rep).status_code == 403
    assert login(other_hotel()["manager"]).post(f"{API}/loss-reports", json=rep).status_code == 404  # not their room
    for bad in ({"lost_on": "2999-01-01"}, {"description": "a\x00b"}):
        assert desk.post(f"{API}/loss-reports", json=rep | bad).status_code == 400
    rid = desk.post(f"{API}/loss-reports", json=rep).json()["id"]
    assert as_(h, "manager").get(f"{API}/loss-reports/{rid}/matches").status_code == 200
    got = desk.get(f"{API}/loss-reports/{rid}/matches").json()
    assert [(x["id"], x["score"]) for x in got] == [(best, 5), (near, 1)]
    assert got[0]["why"] == ["same room", "found within 3 days", "word: black", "word: charger"]
    assert as_(h, "supervisor").get(f"{API}/loss-reports/{rid}/matches").status_code == 403
    assert login(other_hotel()["manager"]).get(f"{API}/loss-reports/{rid}/matches").status_code == 404
    assert events(h, "loss_reported") == [{"report_id": rid, "category": "electronics", "room_id": str(h["101"])}]
    # Once a return is waiting for approval, the item is no longer offered as a match.
    assert desk.post(f"{API}/lost-items/{best}/return-request", json={"id_checked": True, "guest_ref": "BK-1"}).status_code == 204
    assert [x["id"] for x in desk.get(f"{API}/loss-reports/{rid}/matches").json()] == [near]


def test_loss_report_list_match_and_close(h):
    desk, mgr = as_(h, "front_desk"), as_(h, "manager")
    rep = {"description": "Lost a black charger", "category": "electronics", "room_id": str(h["101"]), "guest_ref": "BK-9"}
    assert desk.post(f"{API}/loss-reports", json=rep | {"guest_ref": "Ann Lee"}).json()["code"] == "BAD_INPUT"
    first, second = (desk.post(f"{API}/loss-reports", json=rep).json()["id"] for _ in range(2))
    assert audits(first)[-1][0] == "loss_report.loss_reported" and "BK-9" not in str(audits(first))
    got = mgr.get(f"{API}/loss-reports").json()
    assert [x["id"] for x in got] == [second, first] and got[0]["guest_ref"] == "BK-9" and got[0]["number"] == "101"
    for role in ("staff", "supervisor", "admin", "maintenance"):
        assert as_(h, role).get(f"{API}/loss-reports").status_code == 403
        assert as_(h, role).post(f"{API}/loss-reports/{first}/close").status_code == 403

    iid = new_item(h)  # asking the return from a report marks that report matched
    ask = {"guest_ref": "BK-9", "id_checked": True}
    assert desk.post(f"{API}/lost-items/{iid}/return-request", json=ask | {"report_id": str(uuid.uuid4())}).status_code == 404
    assert desk.post(f"{API}/lost-items/{iid}/return-request", json=ask | {"report_id": first}).status_code == 204
    assert [x["id"] for x in desk.get(f"{API}/loss-reports").json()] == [second]
    assert [(x["id"], x["lost_item_id"]) for x in desk.get(f"{API}/loss-reports?status=matched").json()] == [(first, iid)]
    assert events(h, "loss_matched") == [{"report_id": first, "item_id": iid}]

    assert desk.post(f"{API}/loss-reports/{second}/close").status_code == 204
    assert desk.post(f"{API}/loss-reports/{second}/close").json()["code"] == "WRONG_STATE"
    assert desk.post(f"{API}/loss-reports/{first}/close").json()["code"] == "WRONG_STATE"  # matched, not open
    assert desk.get(f"{API}/loss-reports").json() == [] and len(desk.get(f"{API}/loss-reports?status=closed").json()) == 1
    assert events(h, "loss_closed") == [{"report_id": second}]

    assert mgr.post(f"{API}/lost-items/{iid}/reject-return").status_code == 204  # wrong match: the report opens again
    assert [(x["id"], x["lost_item_id"]) for x in desk.get(f"{API}/loss-reports").json()] == [(first, None)]
    assert events(h, "loss_reopened") == [{"report_id": first, "item_id": iid}]
    assert audits(first)[-1][0] == "loss_report.loss_reopened"
    assert desk.post(f"{API}/loss-reports/{first}/close").status_code == 204

    other = login(other_hotel()["manager"])  # hotel wall
    third = desk.post(f"{API}/loss-reports", json=rep).json()["id"]
    assert other.get(f"{API}/loss-reports").json() == []
    assert other.post(f"{API}/loss-reports/{third}/close").status_code == 404
    mine = other.post(f"{API}/lost-items", json=ITEM | {"place": "lobby"}).json()["id"]  # their own item, our report
    assert other.post(f"{API}/lost-items/{mine}/return-request", json=ask | {"report_id": third}).status_code == 404
    assert [x["id"] for x in desk.get(f"{API}/loss-reports").json()] == [third]


def test_item_photo_has_no_exif_and_only_the_desk_sees_it(h):
    staff = as_(h, "staff")
    mine, theirs = new_item(h, "staff"), new_item(h, "supervisor")
    put = lambda cl, i, raw: cl.put(f"{API}/lost-items/{i}/photos/item", content=raw,  # noqa: E731
                                    headers={"Content-Type": "image/jpeg"})  # fmt: skip
    assert put(staff, theirs, jpeg()).status_code == 404  # a cleaner adds photos to their own items only
    assert put(staff, mine, b"not a photo").json()["code"] == "BAD_PHOTO"
    assert put(as_(h, "maintenance"), mine, jpeg()).status_code == 403
    assert put(login(other_hotel()["manager"]), mine, jpeg()).status_code == 404
    r = put(staff, mine, jpeg())
    assert r.status_code == 201 and r.json() == {"slot": "item"}  # no photo id
    assert [a for a, *_ in audits(mine)][-1] == "lost_item.photo_added"
    for role in ("front_desk", "supervisor", "manager"):
        assert put(as_(h, role), new_item(h, role), jpeg()).status_code == 201
    passport = new_item(h, "staff", category="documents", description="Passport")
    assert put(staff, passport, jpeg()).json()["code"] == "NO_ID_PHOTO"  # never an ID image
    with owner().connect() as c:
        assert c.execute(text("SELECT count(*) FROM photos WHERE lost_item_id = :i"), {"i": passport}).scalar_one() == 0

    desk = as_(h, "front_desk")
    assert [x["has_photo"] for x in desk.get(f"{API}/lost-items").json() if x["id"] == mine] == [True]
    got = desk.get(f"{API}/lost-items/{mine}/photos/item")
    assert got.status_code == 200 and got.headers["cache-control"] == "no-store"
    with owner().connect() as c:
        pid = c.execute(text("SELECT id FROM photos WHERE lost_item_id = :i"), {"i": mine}).scalar_one()
    with Image.open(photo_path(pid)) as im:
        assert not im.getexif() and "exif" not in im.info
    assert b"SECRETNOTE" not in got.content
    assert as_(h, "admin").get(f"{API}/lost-items/{mine}/photos/item").status_code == 200  # the cards on Admin > Lost and found
    for role in ("supervisor", "staff"):
        assert as_(h, role).get(f"{API}/lost-items/{mine}/photos/item").status_code == 403
    assert as_(h, "supervisor").get(f"{API}/photos/{pid}").status_code == 404  # not by the cleaning-photo route either
    assert login(other_hotel()["manager"]).get(f"{API}/lost-items/{mine}/photos/item").status_code == 404
    assert desk.get(f"{API}/lost-items/{theirs}/photos/item").status_code == 404


def test_admin_audit_history(h):
    iid, desk, mgr, adm = new_item(h), as_(h, "front_desk"), as_(h, "manager"), as_(h, "admin")
    assert as_(h, "supervisor").patch(f"{API}/lost-items/{iid}/storage", json={"storage_place": "Safe 2"}).status_code == 204
    assert desk.post(f"{API}/lost-items/{iid}/return-request", json={"guest_ref": "BK-7", "id_checked": True}).status_code == 204
    assert mgr.post(f"{API}/lost-items/{iid}/reject-return").status_code == 204
    url = f"{API}/lost-items/audit"
    for role in ("front_desk", "supervisor", "manager", "staff"):
        assert as_(h, role).get(url).status_code == 403
    rows = adm.get(f"{url}?item_id={iid}").json()
    assert [r["action"] for r in rows] == ["lost_item.return_rejected", "lost_item.return_requested",
                                           "lost_item.item_moved", "lost_item.item_found"]  # fmt: skip
    assert rows[2]["before"] == {"storage_place": None} and rows[2]["after"] == {"storage_place": "Safe 2"}
    assert "BK-7" not in str(rows) and str(h["front_desk"]) not in str(rows)  # no booking reference, no user id
    assert {r["number"] for r in rows} == {"101"} and not any(k.endswith("_id") for r in rows for k in r["after"])  # the room's number, no ids
    assert rows[1]["who"] and rows[0]["description"] == ITEM["description"]
    assert len(adm.get(url).json()) >= 4
    other = other_admin()  # hotel wall
    assert other.get(f"{url}?item_id={iid}").status_code == 404 and other.get(url).json() == []


def test_a_valuable_item_moves_with_a_reason_and_leaves_the_safe_after_a_question(h):
    iid, sup = new_item(h, valuable=True, storage_place="Desk SAFE"), as_(h, "supervisor")
    move = lambda i, place, **k: sup.patch(f"{API}/lost-items/{i}/storage", json={"storage_place": place} | k)  # noqa: E731
    code = lambda r: (r.status_code, r.json()["code"])  # noqa: E731
    assert code(move(iid, "Safe 2")) == (400, "MOVE_REASON")
    assert move(iid, "Safe 2", reason="   ").status_code == 400
    assert move(iid, "Safe 2", reason="Desk safe is full").status_code == 204  # safe to safe: no question
    assert code(move(iid, "Shelf 1", reason="Police visit")) == (409, "LEAVES_SAFE")
    assert code(move(iid, "Unsafe shelf", reason="Police visit")) == (409, "LEAVES_SAFE")  # the word safe, not the letters
    assert code(move(iid, "Shelf 1", leaves_safe=True)) == (400, "MOVE_REASON")
    assert len(audits(iid)) == 2  # refused moves change nothing
    assert move(iid, "Shelf 1", reason="Police visit", leaves_safe=True).status_code == 204
    assert move(iid, "Shelf 2", reason="Tidy up").status_code == 204  # it was not in a safe
    rows = as_(h, "admin").get(f"{API}/lost-items/audit?item_id={iid}").json()
    assert [(r["before"]["storage_place"], r["after"]["storage_place"], r["after"]["reason"]) for r in rows[:3]] == [
        ("Shelf 1", "Shelf 2", "Tidy up"), ("Safe 2", "Shelf 1", "Police visit"), ("Desk SAFE", "Safe 2", "Desk safe is full")]  # fmt: skip
    assert move(new_item(h, storage_place="Safe 1"), "Shelf 1").status_code == 204  # not valuable: as before
