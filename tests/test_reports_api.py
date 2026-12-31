"""Daily report on real PostgreSQL: real Start / Finish / Pass / Fail / Ready events, then moved to fixed hotel-clock
times so every number can be checked by hand. Roles, hotel walls and the hotel's time zone. Fake data only."""

import datetime
import uuid
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from tests.conftest import owner
from tests.test_auth import client, hotel, login  # noqa: F401 (fixture)
from tests.test_guest_requests_api import stayover_task
from tests.test_lost_found_api import as_, new_item
from tests.test_minibar_api import finish
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_tasks_api import API, MUST, checkout, cleaner, clean_once, h, other_hotel, work  # noqa: F401 (fixture)

DAY = "2026-03-10"
TZ = "Asia/Kolkata"


def at(c, hhmm, day=DAY):
    return c.execute(text(f"SELECT CAST(:t AS timestamp) AT TIME ZONE '{TZ}'"), {"t": f"{day} {hhmm}"}).scalar()


def stamp(h, n, name, *times):
    """Move this room's events of one kind (oldest first) to fixed hotel-clock times on DAY."""
    with owner().begin() as c:
        ids = c.execute(text("SELECT id FROM events_outbox WHERE hotel_id = :h AND event_name = :n "
                             "AND payload->>'room_id' = :r ORDER BY created_at, id"),
                        {"h": h["id"], "n": name, "r": str(h[n])}).scalars().all()  # fmt: skip
        assert len(ids) == len(times), (name, n, ids)
        for i, t in zip(ids, times):
            c.execute(text("UPDATE events_outbox SET created_at = :t WHERE id = :i"), {"t": at(c, t), "i": i})


def report(who, day=DAY):
    return (who if not isinstance(who, uuid.UUID) else login(who)).get(f"{API}/reports/daily", params={"date": day})


def values(r):
    return {k: v["value"] for k, v in r.json()["numbers"].items()}


def test_daily_numbers_by_hand(h):
    sup = login(h["supervisor"])
    t1 = clean_once(h, "101")  # Start, Finish, Pass, Ready
    assert sup.post(f"{API}/tasks/{t1}/pass").status_code == 204
    work()
    t2 = clean_once(h, "102")  # Start, Finish, Fail, Start, Finish, Pass, Ready
    assert sup.post(f"{API}/tasks/{t2}/fail").status_code == 204
    work()
    me = cleaner(h)
    me.post(f"{API}/tasks/{t2}/start")
    assert me.post(f"{API}/tasks/{t2}/finish", json={"done": MUST, "restocked": True}).status_code == 204
    work()
    assert sup.post(f"{API}/tasks/{t2}/pass").status_code == 204
    work()

    # 101: checkout 09:00, Start 09:10, Finish 09:40 (30 min), Ready 09:50 (50 min after checkout), no arrival time.
    for name, times in (("pms.checkout", ["09:00"]), ("cleaning_started", ["09:10"]), ("cleaning_done", ["09:40"]),
                        ("inspection_passed", ["09:50"]), ("room_ready", ["09:50"])):  # fmt: skip
        stamp(h, "101", name, *times)
    # 102: checkout 10:00, rounds of 20 and 10 min, Ready 10:50 (50 min). The guest was due 10:40: late.
    for name, times in (("pms.checkout", ["10:00"]), ("cleaning_started", ["10:05", "10:35"]),
                        ("cleaning_done", ["10:25", "10:45"]), ("inspection_failed", ["10:30"]),
                        ("inspection_passed", ["10:50"]), ("room_ready", ["10:50"])):  # fmt: skip
        stamp(h, "102", name, *times)
    with owner().begin() as c:
        c.execute(text("INSERT INTO events_outbox (hotel_id, event_name, idempotency_key, payload, created_at, created_by, updated_by) "
                       "VALUES (:h, 'arrival_time_set', 'test-arrival', CAST(:p AS jsonb), :c, 'test', 'test')"),
                  {"h": h["id"], "p": f'{{"room_id": "{h["102"]}", "at": "{at(c, "10:40").isoformat()}"}}', "c": at(c, "10:30")})  # fmt: skip
        # 101: an arrival time of 22:00 the day before is the guest who checked out at 09:00, so not late.
        c.execute(text("INSERT INTO events_outbox (hotel_id, event_name, idempotency_key, payload, created_at, created_by, updated_by) "
                       "VALUES (:h, 'arrival_time_set', 'test-arrival-old', CAST(:p AS jsonb), :c, 'test', 'test')"),
                  {"h": h["id"], "p": f'{{"room_id": "{h["101"]}", "at": "{at(c, "22:00", "2026-03-09").isoformat()}"}}',
                   "c": at(c, "21:00", "2026-03-09")})  # fmt: skip

    r = report(h["manager"])
    assert r.status_code == 200, r.text
    assert (r.json()["date"], r.json()["time_zone"]) == (DAY, TZ)
    assert values(r) == {
        "cleanings_finished": 3, "avg_cleaning_minutes": 20.0,  # (30 + 20 + 10) / 3
        "avg_stayover_minutes": None, "avg_departure_minutes": 20.0,  # all three after a checkout
        "inspections_passed": 2, "inspections_failed": 1, "pass_rate": 66.7, "rework_rate": 33.3,
        "first_time_pass_rate": 50.0,  # 101 passed first time, 102 after a Fail
        "rooms_ready": 2, "checkout_to_ready_minutes": 50.0, "late_rooms": 1, "green_skips": 0, "minibar_items": 0,
        "items_found": 0, "items_returned": 0, "items_disposed": 0,
        "repairs_reported": 0, "repairs_fixed": 0, "avg_repair_minutes": None,
    }  # fmt: skip
    assert all(v["formula"] for v in r.json()["numbers"].values())
    assert r.json()["cleaners"] == [{"name": "Fake staff", "cleanings_finished": 3, "avg_cleaning_minutes": 20.0,
                                     "inspections_failed": 1, "inspections_passed": 2, "pass_rate": 66.7,
                                     "rooms_per_hour": 3.0}]  # 3 rooms in 60 timed minutes  # fmt: skip
    assert report(h["supervisor"]).json() == r.json()

    # The day before: nothing, and a rate with nothing to divide by is null, not 0.
    empty = values(report(h["manager"], "2026-03-09"))
    assert (empty["cleanings_finished"], empty["pass_rate"], empty["checkout_to_ready_minutes"]) == (0, None, None)
    # Another hotel's manager sees none of it.
    assert values(report(other_hotel()["manager"]))["cleanings_finished"] == 0
    assert report(other_hotel()["supervisor"]).json()["cleaners"] == []


def test_productivity_by_cleaning_type_green_and_minibar(h, empty_queue):  # noqa: F811
    stayover_task(h, "102")
    assert finish(h, {"juice": 1}).status_code == 204
    work()
    checkout(h, "101")
    assert finish(h, {"water": 2}).status_code == 204
    work()
    stamp(h, "102", "cleaning_started", "10:00")
    stamp(h, "102", "cleaning_done", "10:15")  # stay-over: 15 min
    stamp(h, "101", "cleaning_started", "09:00")
    stamp(h, "101", "cleaning_done", "09:40")  # departure: 40 min
    with owner().begin() as c:  # 102 chose green twice (one room), 101 only turned it off
        for i, (n, on) in enumerate((("102", "true"), ("102", "true"), ("101", "false"))):
            c.execute(text("INSERT INTO events_outbox (hotel_id, event_name, idempotency_key, payload, created_at, created_by, updated_by) "
                           f"VALUES (:h, 'green_option_set', 'test-green-{i}', CAST(:p AS jsonb), :c, 'guest', 'guest')"),
                      {"h": h["id"], "p": f'{{"room_id": "{h[n]}", "on": {on}, "day": "{DAY}"}}', "c": at(c, "08:00")})  # fmt: skip
    v = values(report(h["manager"]))
    assert (v["avg_stayover_minutes"], v["avg_departure_minutes"], v["green_skips"], v["minibar_items"]) == (15.0, 40.0, 1, 3)
    assert v["first_time_pass_rate"] is None  # no Pass: nothing to divide by
    assert report(h["manager"]).json()["cleaners"] == [{
        "name": "Fake staff", "cleanings_finished": 2, "avg_cleaning_minutes": 27.5, "inspections_failed": 0,
        "inspections_passed": 0, "pass_rate": None, "rooms_per_hour": 2.2}]  # 2 rooms in 55 min  # fmt: skip


def test_the_day_follows_the_hotel_clock(h):
    """23:59 and 00:01 hotel time are the same UTC date in India, but two hotel days."""
    new_item(h)
    new_item(h)
    with owner().begin() as c:
        ids = c.execute(text("SELECT id FROM events_outbox WHERE hotel_id = :h AND event_name = 'item_found' ORDER BY created_at"),
                        {"h": h["id"]}).scalars().all()  # fmt: skip
        c.execute(text("UPDATE events_outbox SET created_at = :t WHERE id = :i"), {"t": at(c, "23:59"), "i": ids[0]})
        c.execute(text("UPDATE events_outbox SET created_at = :t WHERE id = :i"), {"t": at(c, "00:01", "2026-03-11"), "i": ids[1]})
    assert values(report(h["manager"]))["items_found"] == 1
    assert values(report(h["manager"], "2026-03-11"))["items_found"] == 1


def test_roles_and_bad_input(h):
    for role in ("front_desk", "staff", "maintenance", "admin"):
        assert report(as_(h, role)).status_code == 403, role
    assert report(client()).status_code == 401
    for d in ("10-03-2026", "2999-01-01", "0001-01-01"):
        assert report(h["manager"], d).status_code == 400, d
    assert login(h["manager"]).get(f"{API}/reports/week", params={"date": "2000-01-01"}).status_code == 200
    r = login(h["supervisor"]).get(f"{API}/reports/daily")  # no date: today, hotel time
    assert r.status_code == 200 and r.json()["time_zone"] == TZ


@pytest.mark.parametrize("hour", [0, 12, 23])  # just after midnight, midday, just before midnight on the hotel's clock
def test_a_day_after_the_hotels_today_is_refused(h, hour):
    """The hotel's clock decides what is a future day: in most zones the UTC date is another day around midnight."""
    now = datetime.datetime.now(datetime.UTC)
    tz = next(z for n in range(-14, 13) if now.astimezone(ZoneInfo(z := f"Etc/GMT{n:+d}")).hour == hour)
    with owner().begin() as c:
        c.execute(text("UPDATE hotels SET time_zone = :z WHERE id = :h"), {"z": tz, "h": h["id"]})
    today = now.astimezone(ZoneInfo(tz)).date()
    day = datetime.timedelta(days=1)
    for role in ("manager", "supervisor"):
        for path in ("daily", "week"):
            ask = lambda d: login(h[role]).get(f"{API}/reports/{path}", params={"date": str(d)})  # noqa: B023, E731
            for d in (today, today - day):
                r = ask(d)
                assert r.status_code == 200, (role, path, d)
                last = r.json() if path == "daily" else r.json()[-1]
                assert last["date"] == str(d) and last["today"] == str(today)
            for d in (today + day, today + 400 * day, "9999-12-31"):
                r = ask(d)
                assert (r.status_code, r.json()["code"], r.json()["message"]) == (400, "FUTURE_DATE", "Choose today or an earlier date."), (role, path, d)
    r = report(h["manager"], "")  # an empty date
    assert r.status_code == 400 and r.json()["code"] == "BAD_INPUT"


def test_week_is_seven_daily_reports(h):
    clean_once(h, "101")
    stamp(h, "101", "cleaning_done", "09:40")  # Finish on DAY (03-10)
    r = login(h["manager"]).get(f"{API}/reports/week", params={"date": "2026-03-12"})
    assert r.status_code == 200
    days = [(d["date"], d["numbers"]["cleanings_finished"]["value"]) for d in r.json()]
    assert days == [("2026-03-06", 0), ("2026-03-07", 0), ("2026-03-08", 0), ("2026-03-09", 0),
                    ("2026-03-10", 1), ("2026-03-11", 0), ("2026-03-12", 0)]  # fmt: skip
    assert len(login(h["supervisor"]).get(f"{API}/reports/week").json()) == 7  # no date: ends today
    assert as_(h, "front_desk").get(f"{API}/reports/week").status_code == 403
