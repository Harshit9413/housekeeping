"""Lost & Found (0016): the rules the database itself guards. Fake data only."""

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from tests.conftest import owner
from tests.test_migrations import add, hotel

HOLD = "2027-01-15 00:00+00"


def item(c, h, **cols):
    return add(c, "lost_items", **{"hotel_id": h, "place": "lobby", "description": "Black phone",
                                   "category": "electronics", "hold_until": HOLD} | cols)


@pytest.mark.parametrize(("cols", "rule"), [
    ({"place": None}, "ck_lost_items_where"),  # no room and no place
    ({"description": "  "}, "ck_lost_items_description"),
    ({"category": "pets"}, "ck_lost_items_category"),
    ({"status": "lost"}, "ck_lost_items_status"),
    ({"return_approved_by": "u1"}, "ck_lost_items_two_people"),  # approval without a request
    ({"return_requested_by": "u1", "return_approved_by": "u1"}, "ck_lost_items_two_people"),  # self-approval
    ({"status": "returned", "return_requested_by": "u1", "return_approved_by": "u2",
      "returned_at": "2026-12-15 10:00+00"}, "ck_lost_items_returned"),  # no ID check
    ({"status": "returned", "id_checked": True, "returned_at": "2026-12-15 10:00+00"}, "ck_lost_items_returned"),  # no approval
    ({"status": "disposed", "disposed_by": "m1", "disposed_at": "2027-01-14 23:59+00"}, "ck_lost_items_disposed"),  # too early
    ({"status": "disposed", "disposed_at": "2027-02-01 00:00+00"}, "ck_lost_items_disposed"),  # nobody named
])
def test_bad_lost_item_is_rejected(cols, rule):
    with owner().connect() as c:
        h = hotel(c)
        with pytest.raises(IntegrityError, match=rule):
            item(c, h, **cols)


def test_good_return_and_disposal_are_accepted():
    with owner().connect() as c:
        h = hotel(c)
        rm = add(c, "rooms", hotel_id=h, number="101", floor=1)
        item(c, h, room_id=rm, place=None, valuable=True, status="returned", guest_ref="RES-1", return_requested_by="u1",
             id_checked=True, return_approved_by="u2", returned_at="2026-12-15 10:00+00")  # fmt: skip
        item(c, h, status="disposed", disposed_by="m1", disposed_at=HOLD)


@pytest.mark.parametrize(("cols", "rule"), [
    ({"description": ""}, "ck_loss_reports_description"),
    ({"category": "pets"}, "ck_loss_reports_category"),
    ({"status": "found"}, "ck_loss_reports_status"),
    ({"status": "matched"}, "ck_loss_reports_matched"),  # matched to nothing
])
def test_bad_loss_report_is_rejected(cols, rule):
    with owner().connect() as c:
        h = hotel(c)
        with pytest.raises(IntegrityError, match=rule):
            add(c, "loss_reports", **{"hotel_id": h, "description": "Black phone", "category": "electronics"} | cols)


def test_loss_report_and_item_photo_cannot_point_to_another_hotel():
    with owner().connect() as c:
        a, b = hotel(c, "Fake Hotel A"), hotel(c, "Fake Hotel B")
        other = item(c, b)
        with pytest.raises(IntegrityError, match="fk_loss_reports_hotel_id_lost_item_id"):
            add(c, "loss_reports", hotel_id=a, description="Phone", category="electronics", status="matched", lost_item_id=other)
        c.rollback()
        a, b = hotel(c, "Fake Hotel A"), hotel(c, "Fake Hotel B")
        with pytest.raises(IntegrityError, match="fk_photos_hotel_id_lost_item_id"):
            add(c, "photos", hotel_id=a, lost_item_id=item(c, b), slot="item", sha256="0" * 64)


def test_photo_belongs_to_a_task_or_an_item_never_both():
    with owner().connect() as c:
        h = hotel(c)
        rm = add(c, "rooms", hotel_id=h, number="101", floor=1)
        s = add(c, "staff", hotel_id=h, display_name="Cleaner 1", staff_kind="cleaner")
        t, li = add(c, "tasks", hotel_id=h, room_id=rm, staff_id=s), item(c, h)
        add(c, "photos", hotel_id=h, lost_item_id=li, slot="item", sha256="0" * 64)  # a good item photo
        add(c, "photos", hotel_id=h, task_id=t, slot="bed", sha256="0" * 64)  # task photos still work
        for cols in ({"task_id": t, "lost_item_id": li, "slot": "item"},  # both
                     {"slot": "bed"},  # neither
                     {"task_id": t, "slot": "item"},  # 'item' slot on a task
                     {"lost_item_id": li, "slot": "bed"}):  # a room slot on an item
            c.execute(text("SAVEPOINT p"))
            with pytest.raises(IntegrityError, match="ck_photos_one_owner"):
                add(c, "photos", hotel_id=h, sha256="0" * 64, **cols)
            c.execute(text("ROLLBACK TO SAVEPOINT p"))


def test_no_id_image_or_guest_contact_column():
    """An ID is looked at, never stored; a guest is only a PMS reference."""
    banned = ("id_image", "id_photo", "id_card", "id_number", "passport", "guest_name", "phone", "email", "address")
    cols = {(t, col["name"]) for t in ("lost_items", "loss_reports", "photos") for col in inspect(owner()).get_columns(t)}
    assert [tc for tc in cols if any(b in tc[1] for b in banned)] == []
