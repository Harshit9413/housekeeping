"""Daily report on real PostgreSQL: real Start / Finish / Pass / Fail / Ready events, then moved to fixed hotel-clock
times so every number can be checked by hand. Roles, hotel walls and the hotel's time zone. Fake data only."""

import uuid

from sqlalchemy import text

from tests.conftest import owner
from tests.test_auth import client, hotel, login  # noqa: F401 (fixture)
from tests.test_lost_found_api import as_, new_item
from tests.test_tasks_api import API, MUST, cleaner, clean_once, h, other_hotel, work  # noqa: F401 (fixture)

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
        "inspections_passed": 2, "inspections_failed": 1, "pass_rate": 66.7, "rework_rate": 33.3,
        "rooms_ready": 2, "checkout_to_ready_minutes": 50.0, "late_rooms": 1,
        "items_found": 0, "items_returned": 0, "items_disposed": 0,
    }  # fmt: skip
    assert all(v["formula"] for v in r.json()["numbers"].values())
    assert r.json()["cleaners"] == [{"name": "Fake staff", "cleanings_finished": 3, "avg_cleaning_minutes": 20.0,
                                     "inspections_failed": 1}]  # fmt: skip
    assert report(h["supervisor"]).json() == r.json()

    # The day before: nothing, and a rate with nothing to divide by is null, not 0.
    empty = values(report(h["manager"], "2026-03-09"))
    assert (empty["cleanings_finished"], empty["pass_rate"], empty["checkout_to_ready_minutes"]) == (0, None, None)
    # Another hotel's manager sees none of it.
    assert values(report(other_hotel()["manager"]))["cleanings_finished"] == 0
    assert report(other_hotel()["supervisor"]).json()["cleaners"] == []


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
    assert report(h["manager"], "10-03-2026").status_code == 400
    r = login(h["supervisor"]).get(f"{API}/reports/daily")  # no date: today, hotel time
    assert r.status_code == 200 and r.json()["time_zone"] == TZ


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
