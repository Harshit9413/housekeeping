"""Guest requests by QR code on real PostgreSQL: the public page (token in the body), who gets a request, the lists,
Done, checkout cancels, a new QR code, hotel walls. Fake data only."""

import pytest
from sqlalchemy import text

from api import auth
from db.rooms import change_room
from tests.conftest import owner
from tests.test_admin import other_admin
from tests.test_auth import add, client, hotel, login, pin_login  # noqa: F401 (fixture)
from db.events import add_event
from tests.test_photos import jpeg
from tests.test_tasks_api import API, board, change, checkout, cleaner, damage, fixer, flags, h, other_hotel, work  # noqa: F401 (fixture)
from worker.agents.a01_assignment import WHY_HELD


def token(h, n):
    with owner().connect() as c:
        return c.execute(text("SELECT guest_token FROM rooms WHERE id = :r"), {"r": h[n]}).scalar_one()


def ask(tok, item="towels", qty=1, **extra):
    if item == "something_broken":
        extra = {"details": "The shower is cold"} | extra
    return client().post(f"{API}/guest/requests", json={"token": tok, "item": item, "qty": qty} | extra)


def staff_of(user_id):
    with owner().connect() as c:
        return c.execute(text("SELECT id FROM staff WHERE user_id = :u"), {"u": user_id}).scalar_one()


def holder(h, n, item="towels"):
    with owner().connect() as c:
        return c.execute(text("SELECT staff_id FROM guest_requests WHERE room_id = :r AND item = :i AND status = 'open'"),
                         {"r": h[n], "i": item}).scalar_one()  # fmt: skip


def second_cleaner(h):
    """Another cleaner with a login and a shift today. Returns (user_id, staff_id)."""
    with owner().begin() as c:
        role = c.execute(text("SELECT role_id FROM users WHERE id = :u"), {"u": h["staff"]}).scalar_one()
        u = add(c, "users", hotel_id=h["id"], role_id=role, display_name="Fake staff 2", pin_hash=auth.ph.hash("482193"))
        s = add(c, "staff", hotel_id=h["id"], user_id=u, display_name="Fake staff 2", staff_kind="cleaner", max_credits_per_shift=8)
        c.execute(text("INSERT INTO shifts (hotel_id, staff_id, shift_date, starts_at, ends_at, status, created_by, updated_by) "
                       "SELECT hotel_id, :s, shift_date, starts_at, ends_at, status, 'test', 'test' FROM shifts "
                       "WHERE hotel_id = :h LIMIT 1"), {"h": h["id"], "s": s})  # fmt: skip
    return u, s


def back_in(h, n):
    """A new guest checks in (the room was cleaned or not, it does not matter here)."""
    with owner().begin() as c:
        change_room(c, h["id"], h[n], "user", "test", "fake: new guest", occupancy="occupied")


def test_public_page_refusals(h):
    tok = token(h, "101")
    assert client().post(f"{API}/guest/room", json={"token": tok}).json() == {"room_number": "101", "accepting": True, "open": [],
                                                                         "stayover": True, "green_today": False, "phone": None}
    assert client().post(f"{API}/guest/room", json={"token": "0" * 32}).status_code == 404  # well formed, unknown
    for bad in ("../101", tok.upper(), tok[:-1], 101):  # not 32 lower-case hex: 400, never echoed back
        r = client().post(f"{API}/guest/room", json={"token": bad})
        assert r.status_code == 400 and str(bad) not in str(r.json()["details"])  # not r.text: "101" can be in a request id
    assert ask(tok, "iron").status_code == 400 and ask(tok, qty=4).status_code == 400 and ask(tok, qty=0).status_code == 400
    assert ask(tok, qty="2").status_code == 400 and ask(tok, qty=True).status_code == 400  # strict: no "2", no true
    r = ask(tok, qty=2)
    assert r.status_code == 201 and r.json()["open"] == [{"item": "towels", "qty": 2}]
    assert ask(tok).json()["code"] == "ALREADY_ASKED"  # the same item while it is open: the database says no
    with owner().begin() as c:  # 8 more this hour (closed ones count too): 10 in all
        for _ in range(8):
            add(c, "guest_requests", hotel_id=h["id"], room_id=h["101"], item="blanket", qty=1, status="cancelled")
    assert ask(tok, "pillows").status_code == 201
    assert ask(tok, "toiletries").json()["code"] == "TOO_MANY"
    assert ask(tok, "something_broken").status_code == 429  # the limit comes first, for broken too
    checkout(h, "102")
    assert ask(token(h, "102")).json()["code"] == "NO_GUEST"  # nobody in the room
    assert client().post(f"{API}/guest/room", json={"token": token(h, "102")}).json()["accepting"] is False


def test_who_gets_it_the_rooms_cleaner_then_the_freest_then_nobody(h):
    checkout(h, "101")  # the cleaner holds 101's open task ...
    back_in(h, "101")  # ... and a new guest is already in
    u2, s2 = second_cleaner(h)  # a freer cleaner (no tasks)
    assert ask(token(h, "101")).status_code == 201 and holder(h, "101") == staff_of(h["staff"])  # the room's cleaner
    assert ask(token(h, "102")).status_code == 201 and holder(h, "102") == s2  # no task in 102: the freest
    with owner().begin() as c:
        c.execute(text("UPDATE shifts SET status = 'absent' WHERE hotel_id = :h"), {"h": h["id"]})
    assert ask(token(h, "102"), "pillows").status_code == 201 and holder(h, "102", "pillows") is None  # nobody on shift
    # the lists: the cleaner sees only their own; the desk sees all but never who holds them
    mine = cleaner(h).get(f"{API}/guest-requests/mine").json()
    assert [(x["number"], x["item"], x["qty"]) for x in mine] == [("101", "towels", 1)]
    sup = login(h["supervisor"]).get(f"{API}/guest-requests").json()
    assert [(x["number"], x["item"], x["cleaner"], x["assigned"], x["late"]) for x in sup] == [
        ("101", "towels", "Fake staff", True, False), ("102", "towels", "Fake staff 2", True, False),
        ("102", "pillows", None, False, False)]  # fmt: skip
    desk = login(h["front_desk"]).get(f"{API}/guest-requests").json()
    assert [x["cleaner"] for x in desk] == [None, None, None] and [x["assigned"] for x in desk] == [True, True, False]
    with owner().begin() as c:
        c.execute(text("UPDATE guest_requests SET created_at = now() - interval '31 minutes' WHERE room_id = :r"), {"r": h["101"]})
    assert login(h["manager"]).get(f"{API}/guest-requests").json()[0]["late"] is True
    assert fixer(h).get(f"{API}/guest-requests").status_code == 403 and cleaner(h).get(f"{API}/guest-requests").status_code == 403
    assert client().get(f"{API}/guest-requests").status_code == 401


def test_requests_spread_over_cleaners_but_one_room_stays_with_one(h):
    _, s2 = second_cleaner(h)  # two cleaners on shift, no room tasks: they tie on agent #1's count
    assert ask(token(h, "101")).status_code == 201
    a = holder(h, "101")
    assert ask(token(h, "101"), "pillows").status_code == 201 and holder(h, "101", "pillows") == a  # same room: one trip
    assert ask(token(h, "102")).status_code == 201 and holder(h, "102") == ({staff_of(h["staff"]), s2} - {a}).pop()  # the other one


def test_a_full_day_still_gets_a_cleaner_and_never_a_non_cleaner(h):
    checkout(h, "101")  # the cleaner holds 101's task
    back_in(h, "101")
    with owner().begin() as c:  # a maintenance person on shift takes 101's task; the only cleaner is at their limit
        m = add(c, "staff", hotel_id=h["id"], user_id=h["maintenance"], display_name="Fake fixer", staff_kind="maintenance",
                max_credits_per_shift=8)  # fmt: skip
        c.execute(text("INSERT INTO shifts (hotel_id, staff_id, shift_date, starts_at, ends_at, status, created_by, updated_by) "
                       "SELECT hotel_id, :s, shift_date, starts_at, ends_at, status, 'test', 'test' FROM shifts "
                       "WHERE hotel_id = :h LIMIT 1"), {"h": h["id"], "s": m})  # fmt: skip
        c.execute(text("UPDATE tasks SET staff_id = :s WHERE room_id = :r"), {"s": m, "r": h["101"]})
        c.execute(text("UPDATE staff SET max_credits_per_shift = 0 WHERE staff_kind = 'cleaner' AND hotel_id = :h"), {"h": h["id"]})
    assert ask(token(h, "101")).status_code == 201 and holder(h, "101") == staff_of(h["staff"])  # not the fixer, not nobody


def test_something_broken_is_a_repair(h):
    tok = token(h, "101")
    assert ask(tok, "something_broken").status_code == 201
    assert [(r["number"], r["item"], r["blocks_room"]) for r in fixer(h).get(f"{API}/repairs").json()] == [("101", "other", False)]
    assert ask(tok, "something_broken").json()["code"] == "ALREADY_REPORTED"  # one open report at a time
    assert damage(h["manager"], h, "101", "other", blocks_room=False).json()["code"] == "ALREADY_REPORTED"  # same repair
    assert login(h["manager"]).post(f"{API}/rooms/{h['101']}/repair-done").status_code == 204
    assert ask(tok, "something_broken").status_code == 201  # repaired: a new report is fine


@pytest.fixture
def m(h):  # noqa: F811
    """h plus one maintenance person who gets the repairs."""
    with owner().begin() as c:
        add(c, "staff", hotel_id=h["id"], user_id=h["maintenance"], display_name="Fake fixer", staff_kind="maintenance")
    return h


def seen(tok):
    """What the guest page lists after a reload."""
    return client().post(f"{API}/guest/room", json={"token": tok}).json()["open"]


def mended(h, how):
    """The open repair of room 101: 'start', 'fixed' (Start, photo, Fixed) or 'closed' (the manager's Repair done)."""
    if how == "closed":
        return login(h["manager"]).post(f"{API}/rooms/{h['101']}/repair-done").status_code
    fix = fixer(h)
    [job] = fix.get(f"{API}/repairs/mine").json()
    if how == "fixed":
        assert fix.put(f"{API}/repairs/{job['id']}/photos/fixed", content=jpeg((64, 48)), headers={"Content-Type": "image/jpeg"}).status_code == 201
    return fix.post(f"{API}/repairs/{job['id']}/{how}").status_code


def repair_count(h):
    with owner().connect() as c:
        return c.execute(text("SELECT count(*) FROM repairs WHERE room_id = :r"), {"r": h["101"]}).scalar_one()


COLD = {"item": "something_broken", "status": "assigned", "details": "The shower is cold"}


def test_an_open_repair_is_listed_and_a_repeat_makes_no_second_one(m):
    tok = token(m, "101")
    assert ask(tok, "something_broken").json()["open"] == [COLD]  # straight after sending
    assert seen(tok) == [COLD]  # and after a reload
    assert ask(tok, "something_broken", details=" the SHOWER is cold ").json()["code"] == "ALREADY_REPORTED"
    assert repair_count(m) == 1 and seen(tok) == [COLD]
    assert ask(tok, qty=2).json()["open"] == [{"item": "towels", "qty": 2}, COLD]
    assert ask(tok).json()["code"] == "ALREADY_ASKED"  # towels keep their own answer
    assert mended(m, "start") == 204
    assert seen(tok)[1]["status"] == "fixing"


@pytest.mark.parametrize("how", ["fixed", "closed"])
def test_a_finished_repair_leaves_the_list_and_a_new_one_is_fine(m, how):
    tok = token(m, "101")
    ask(tok, "something_broken")
    if how == "fixed":
        assert mended(m, "start") == 204
    assert mended(m, how) == 204
    assert seen(tok) == []
    assert ask(tok, "something_broken", details="Now the lamp").json()["open"] == [COLD | {"details": "Now the lamp"}]
    assert repair_count(m) == 2


def test_a_repair_that_was_not_fixed_is_back_on_the_list(m):
    tok = token(m, "101")
    ask(tok, "something_broken")
    assert mended(m, "start") == mended(m, "fixed") == 204
    sup = login(m["supervisor"])
    [job] = sup.get(f"{API}/repairs/fixed").json()
    assert sup.post(f"{API}/repairs/{job['id']}/check", json={"good": False}).status_code == 204
    assert seen(tok) == [COLD]


@pytest.mark.parametrize("fixed_before", [False, True])
def test_the_next_guest_never_sees_the_last_guests_repair(m, fixed_before):
    tok = token(m, "101")
    ask(tok, "something_broken")
    if fixed_before:  # fixed, the guest leaves, and only then the supervisor says "not fixed": it is open again
        assert mended(m, "start") == mended(m, "fixed") == 204
    checkout(m, "101")
    if fixed_before:
        sup = login(m["supervisor"])
        [job] = sup.get(f"{API}/repairs/fixed").json()
        assert sup.post(f"{API}/repairs/{job['id']}/check", json={"good": False}).status_code == 204
    back_in(m, "101")  # a new guest, the same QR code
    assert seen(tok) == []
    assert len(login(m["manager"]).get(f"{API}/repairs").json()) == 1  # the staff still have it
    assert ask(tok, "something_broken", details="The lamp").json()["open"] == [COLD | {"status": "new", "details": "The lamp"}]
    assert len(login(m["manager"]).get(f"{API}/repairs").json()) == 2


def test_a_staff_report_is_not_the_guests(h):
    tok = token(h, "101")
    assert damage(h["manager"], h, "101", "other", blocks_room=False).status_code == 204
    assert seen(tok) == []
    assert ask(tok, "something_broken").status_code == 201  # what the staff noted does not stop the guest


def test_what_is_broken_is_saved_and_shown_to_staff(h):
    words = "The <b>shower</b> is cold.\nनल टूटा है & \"drips\""
    assert ask(token(h, "101"), "something_broken", details=f"  {words}\n ").status_code == 201
    for who in (fixer(h), login(h["manager"]), login(h["supervisor"])):  # the same text, not changed; the pages show it as plain text
        assert [r["details"] for r in who.get(f"{API}/repairs").json()] == [words]
    with owner().connect() as c:  # the guest's words stay in one place
        assert "shower" not in c.execute(text("SELECT payload::text FROM events_outbox WHERE hotel_id = :h AND event_name = 'repair_requested'"),
                                         {"h": h["id"]}).scalar_one()  # fmt: skip


def test_what_is_broken_is_needed_and_at_most_300_characters(h):
    tok = token(h, "101")
    no_details = client().post(f"{API}/guest/requests", json={"token": tok, "item": "something_broken", "qty": 1})
    for r in (no_details, *(ask(tok, "something_broken", details=bad) for bad in (None, "", " \n\t ", "x" * 301, "a\0b", 5, ["x"]))):
        assert (r.status_code, r.json()["code"]) == (400, "BAD_INPUT")
    assert fixer(h).get(f"{API}/repairs").json() == []  # nothing was saved
    assert ask(tok, "something_broken", details=f" {'म' * 300} ").status_code == 201  # 300 after the spaces are gone
    for item in ("towels", "pillows", "blanket", "toiletries"):  # one tap, no details, as before
        assert ask(tok, item).status_code == 201


def test_reports_without_details_still_show(h):
    assert damage(h["manager"], h, "101", "leak").status_code == 204  # staff reports, and every report from before 0026
    assert [(r["item"], r["details"]) for r in fixer(h).get(f"{API}/repairs").json()] == [("leak", None)]


def test_done_rules(h):
    checkout(h, "101")
    back_in(h, "101")
    u2, _ = second_cleaner(h)
    ask(token(h, "101"))  # the first cleaner's
    ask(token(h, "102"))  # the second cleaner's (the freest)
    mine, theirs = (g["id"] for g in login(h["supervisor"]).get(f"{API}/guest-requests").json())
    other = client()
    assert pin_login(other, u2).status_code == 200
    assert other.post(f"{API}/guest-requests/{mine}/done").status_code == 404  # not their request
    assert cleaner(h).post(f"{API}/guest-requests/{mine}/done").status_code == 204
    assert cleaner(h).post(f"{API}/guest-requests/{mine}/done").json()["code"] == "WRONG_STATE"
    assert fixer(h).post(f"{API}/guest-requests/{theirs}/done").status_code == 403
    assert login(other_hotel()["supervisor"]).post(f"{API}/guest-requests/{theirs}/done").status_code == 404
    assert login(h["front_desk"]).post(f"{API}/guest-requests/{theirs}/done").status_code == 204  # the desk closes any
    with owner().connect() as c:
        rows = c.execute(text("SELECT status, done_at IS NOT NULL, updated_by FROM guest_requests WHERE hotel_id = :h "
                              "ORDER BY created_at"), {"h": h["id"]}).all()
    assert [tuple(r) for r in rows] == [("done", True, str(h["staff"])), ("done", True, str(h["front_desk"]))]
    assert ask(token(h, "101")).status_code == 201  # closed: the guest may ask again


def test_checkout_cancels_open_requests(h):
    ask(token(h, "102"))
    ask(token(h, "101"))
    checkout(h, "102")  # through the Orchestrator
    with owner().connect() as c:
        rows = c.execute(text("SELECT r.number, g.status FROM guest_requests g JOIN rooms r ON r.id = g.room_id "
                              "WHERE g.hotel_id = :h ORDER BY r.number"), {"h": h["id"]})
        assert [tuple(r) for r in rows] == [("101", "open"), ("102", "cancelled")]


def test_new_qr_code_and_hotel_walls(h):
    old = token(h, "101")
    qr = login(h["manager"]).get(f"{API}/admin/guest-qr").json()
    assert [(q["number"], q["token"]) for q in qr] == [("101", old), ("102", token(h, "102"))]
    checkout(h, "102")  # an empty room: the admin's card says that requests are off
    assert [q["accepting"] for q in login(h["manager"]).get(f"{API}/admin/guest-qr").json()] == [True, False]
    assert login(h["supervisor"]).get(f"{API}/admin/guest-qr").status_code == 403
    assert login(h["manager"]).post(f"{API}/admin/rooms/{h['101']}/guest-token").status_code == 403  # admin only
    assert other_admin().post(f"{API}/admin/rooms/{h['101']}/guest-token").status_code == 404
    assert other_admin().get(f"{API}/admin/guest-qr").json() == []
    r = login(h["admin"]).post(f"{API}/admin/rooms/{h['101']}/guest-token")
    new = r.json()["token"]
    assert r.status_code == 200 and new != old and new == token(h, "101")
    assert ask(old).status_code == 404 and ask(new).status_code == 201
    with owner().connect() as c:  # the reset is in the audit log, the token is not
        log = c.execute(text("SELECT action, after::text FROM audit_log WHERE row_id = :r"), {"r": h["101"]}).all()
    assert [a for a, _ in log] == ["guest_qr_reset"] and new not in log[0][1] and old not in log[0][1]
    # another hotel's staff never see this hotel's requests
    assert login(other_hotel()["supervisor"]).get(f"{API}/guest-requests").json() == []


# ---- Green option: a stay-over guest skips cleaning today ----


def green(h, n, on=True):
    return client().post(f"{API}/guest/green", json={"token": token(h, n), "on": on})


def last_task(h, n):
    with owner().connect() as c:
        return tuple(c.execute(text("SELECT status, staff_id IS NOT NULL, assign_reason FROM tasks WHERE room_id = :r "
                                    "ORDER BY created_at DESC LIMIT 1"), {"r": h[n]}).one())  # fmt: skip


def stayover_task(h, n):
    assert change(h["supervisor"], h, n, "needs_cleaning").status_code == 204  # the guest stays: a stay-over clean
    work()
    assert last_task(h, n)[:2] == ("assigned", True)


def test_green_holds_the_clean_and_undo_or_staff_give_it_back(h):
    stayover_task(h, "102")
    r = green(h, "102")
    assert r.status_code == 200 and r.json()["green_today"] is True
    assert green(h, "102").json()["code"] == "TRY_AGAIN"  # double tap before the worker ran
    work()
    assert last_task(h, "102") == ("pending", False, WHY_HELD["green"])  # off the cleaner's list
    assert board(h, "supervisor")["102"]["green"] is True and board(h)["101"]["green"] is False
    assert green(h, "102").json()["code"] == "ALREADY_ASKED"
    assert green(h, "102", False).status_code == 200  # "Clean my room after all"
    work()
    assert last_task(h, "102")[:2] == ("assigned", True)
    assert green(h, "102").status_code == 200  # on again (a new room version)
    work()
    assert flags(h["supervisor"], h, "102", "green", True).json()["code"] == "WRONG_STATE"  # only the guest turns it on
    assert flags(h["supervisor"], h, "102", "green", False).status_code == 204  # an old QR code from the last guest: staff undo it
    work()
    assert last_task(h, "102")[:2] == ("assigned", True) and board(h, "supervisor")["102"]["green"] is False


def test_green_refusals(h):
    with owner().begin() as c:
        change_room(c, h["id"], h["101"], "user", "test", "fake: leaves today", occupancy="due_out")
    assert green(h, "101").json()["code"] == "NOT_STAYOVER"  # never for a guest who is leaving
    stayover_task(h, "102")
    me = cleaner(h)
    (t,) = me.get(f"{API}/tasks/mine").json()
    assert me.post(f"{API}/tasks/{t['id']}/start").status_code == 204
    assert green(h, "102").json()["code"] == "CLEANING_STARTED"
    assert green(h, "102", False).json()["code"] == "ALREADY_ASKED"  # nothing to undo


def test_green_at_most_two_days_in_a_row(h):
    with owner().begin() as c:
        today = c.execute(text("SELECT (now() AT TIME ZONE time_zone)::date FROM hotels WHERE id = :h"), {"h": h["id"]}).scalar_one()
        for n, back in (("101", 1), ("101", 2), ("102", 1)):
            day = today.fromordinal(today.toordinal() - back).isoformat()
            add_event(c, h["id"], "green_option_set", f"test:{n}:{back}", {"room_id": h[n], "on": True, "day": day}, by="guest")
    assert green(h, "101").json()["code"] == "CLEAN_DUE"  # skipped yesterday and the day before: cleaned today
    assert green(h, "102").status_code == 200  # one day before: fine


def test_green_counts_only_today_and_checkout_clears_it(h):
    with owner().begin() as c:
        c.execute(text("UPDATE rooms SET green_on = (SELECT (now() AT TIME ZONE time_zone)::date - 1 FROM hotels WHERE id = :h) "
                       "WHERE id = :r"), {"h": h["id"], "r": h["101"]})  # fmt: skip
    stayover_task(h, "101")  # yesterday's green does not hold today's clean
    assert green(h, "102").status_code == 200
    work()
    checkout(h, "102")
    with owner().connect() as c:
        assert c.execute(text("SELECT green_on FROM rooms WHERE id = :r"), {"r": h["102"]}).scalar() is None
    assert last_task(h, "102")[0] in ("assigned", "pending") and board(h, "supervisor")["102"]["green"] is False


def test_guest_rooms_only_without_logins_and_never_a_staff_name(h, monkeypatch):
    """The demo door: the room codes show only while logins are off, for that one hotel. A guest never sees who works here (bug 79)."""
    tok, rooms = token(h, "101"), f"{API}/guest/rooms"
    assert client().get(rooms).json() == []
    assert ask(tok).json()["open"] == [{"item": "towels", "qty": 1}]
    with owner().connect() as c:
        email = "SELECT email FROM users WHERE id = :u"
        ours, theirs = (c.execute(text(email), {"u": u}).scalar_one() for u in (h["manager"], other_hotel()["manager"]))
    monkeypatch.setattr(auth, "NO_LOGIN", theirs)  # another hotel is open: ours stays closed
    assert client().get(rooms).json() == []
    monkeypatch.setattr(auth, "NO_LOGIN", ours)
    checkout(h, "102")
    got = {r["number"]: r["token"] for r in client().get(rooms).json()}
    assert got["101"] == tok and "102" not in got  # an empty room takes no requests
    r = client().post(f"{API}/guest/room", json={"token": tok})
    assert set(r.json()) == {"room_number", "accepting", "open", "stayover", "green_today", "phone"}
    assert r.json()["open"] == [{"item": "towels", "qty": 1}]


def test_the_guest_sees_the_hotels_phone(h):
    see = lambda: client().post(f"{API}/guest/room", json={"token": token(h, "101")}).json()["phone"]  # noqa: E731
    assert see() is None  # not filled in: the page hides it
    with owner().begin() as c:
        c.execute(text("""UPDATE hotels SET settings = settings || '{"contact": {"phone": "+91 141 555 0100", "messages_to": "private@example.test"}}' WHERE id = :h"""),
                  {"h": h["id"]})  # fmt: skip
    assert see() == "+91 141 555 0100"


def test_a_second_different_problem_while_the_first_is_open(m):
    tok = token(m, "101")
    assert ask(tok, "something_broken").status_code == 201
    assert [o["details"] for o in ask(tok, "something_broken", details="The lamp").json()["open"]] == ["The shower is cold", "The lamp"]
    assert ask(tok, "something_broken", details="the lamp").json()["code"] == "ALREADY_REPORTED"
    assert repair_count(m) == 2
    for n in range(8):  # both kinds count for the limit per hour: a page full of reports is not possible
        assert ask(tok, "something_broken", details=f"Problem {n}").status_code == 201
    assert ask(tok, "something_broken", details="One more").json()["code"] == "TOO_MANY"
    assert ask(tok).json()["code"] == "TOO_MANY"
