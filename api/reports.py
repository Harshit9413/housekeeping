"""Daily report for the manager and supervisor: one hotel day, worked out from events_outbox and repairs (read only).

The day runs from local midnight to local midnight in the hotel's time zone. Every number comes with its formula, so a
manager can check it by hand. A rate with nothing to divide by is null, not 0.
"""

import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text

from api.auth import Me, fail, require
from db import hotel_tx

router = APIRouter(prefix="/api/v1")

WINDOW = ("SELECT day, tz, today, day::timestamp AT TIME ZONE tz AS a, (day + 1)::timestamp AT TIME ZONE tz AS b FROM "
          "(SELECT coalesce(CAST(:d AS date), today) AS day, today, tz FROM "
          "(SELECT (now() AT TIME ZONE time_zone)::date AS today, time_zone AS tz FROM hotels WHERE id = :h) t) x")  # fmt: skip
IN_DAY = "e.hotel_id = :h AND e.created_at >= :a AND e.created_at < :b"
# The newest event of a kind for the same task (or room) at or before event e.
NEWEST = ("SELECT {col} FROM events_outbox o WHERE o.hotel_id = e.hotel_id AND o.event_name = '{name}' "
          "AND o.payload->>'{key}' = e.payload->>'{key}' AND o.created_at <= e.created_at ORDER BY o.created_at DESC, o.id DESC LIMIT 1")  # fmt: skip

COUNTS = f"SELECT e.event_name, count(*) FROM events_outbox e WHERE {IN_DAY} GROUP BY 1"

# Each Finish with its minutes from the newest Start before it (a second round after a Fail is timed on its own).
DONE = f"""SELECT e.created_by AS who, e.payload AS p, extract(epoch FROM e.created_at - s.created_at) / 60 AS mins
  FROM events_outbox e LEFT JOIN LATERAL ({NEWEST.format(col="created_at", name="cleaning_started", key="task_id")}) s ON true
  WHERE {IN_DAY} AND e.event_name = 'cleaning_done'"""

# One row per cleaner: cleanings finished and timed, and the Passes and Fails of work that cleaner finished last.
CLEANERS = f"""
WITH x AS (
  SELECT who, 1 AS done, 0 AS fails, 0 AS passes, mins FROM ({DONE}) d
  UNION ALL
  SELECT d.created_by, 0, (e.event_name = 'inspection_failed')::int, (e.event_name = 'inspection_passed')::int, NULL::numeric
  FROM events_outbox e JOIN LATERAL ({NEWEST.format(col="created_by", name="cleaning_done", key="task_id")}) d ON true
  WHERE {IN_DAY} AND e.event_name IN ('inspection_failed', 'inspection_passed')
)
SELECT coalesce(u.display_name, '?') AS name, sum(x.done) AS done, sum(x.fails) AS fails, sum(x.passes) AS passes,
       sum(x.mins) AS mins, count(x.mins) AS timed
FROM x LEFT JOIN users u ON u.hotel_id = :h AND u.id::text = x.who
GROUP BY x.who, u.display_name ORDER BY 1"""

# Productivity: minutes by cleaning type (Finishes saved before the type was added are left out), minibar items,
# Passes with no Fail of the same task before them, and rooms whose guest chose the green option.
EXTRAS = f"""
SELECT sum(mins) FILTER (WHERE p->>'cleaning_type' = 'stayover') AS stay_mins,
       count(mins) FILTER (WHERE p->>'cleaning_type' = 'stayover') AS stay_n,
       sum(mins) FILTER (WHERE p->>'cleaning_type' = 'departure') AS dep_mins,
       count(mins) FILTER (WHERE p->>'cleaning_type' = 'departure') AS dep_n,
       coalesce(sum((p->>'minibar_items')::int), 0) AS minibar,
       (SELECT count(*) FROM events_outbox e WHERE {IN_DAY} AND e.event_name = 'inspection_passed'
          AND NOT EXISTS (SELECT 1 FROM events_outbox f WHERE f.hotel_id = e.hotel_id AND f.event_name = 'inspection_failed'
                          AND f.payload->>'task_id' = e.payload->>'task_id' AND f.created_at < e.created_at)) AS first_pass,
       (SELECT count(DISTINCT e.payload->>'room_id') FROM events_outbox e WHERE {IN_DAY}
          AND e.event_name = 'green_option_set' AND (e.payload->>'on')::boolean) AS green
FROM ({DONE}) d"""

# One row per turnover: a Ready with a checkout of the same room before it and no other Ready in between.
# Late: the newest arrival time set before Ready is earlier than Ready (and not older than 12 hours, as on the board)
# and after the checkout (an arrival time before the checkout belongs to the guest who just left).
TURNOVERS = f"""
SELECT extract(epoch FROM e.created_at - co.created_at) / 60 AS mins,
       coalesce((ar.at)::timestamptz < e.created_at AND (ar.at)::timestamptz > e.created_at - interval '12 hours'
                AND (ar.at)::timestamptz > co.created_at, false) AS late
FROM events_outbox e
JOIN LATERAL ({NEWEST.format(col="created_at", name="pms.checkout", key="room_id")}) co ON true
LEFT JOIN LATERAL ({NEWEST.format(col="payload->>'at' AS at", name="arrival_time_set", key="room_id")}) ar ON true
WHERE {IN_DAY} AND e.event_name = 'room_ready'
  AND NOT EXISTS (SELECT 1 FROM events_outbox p WHERE p.hotel_id = e.hotel_id AND p.event_name = 'room_ready'
                  AND p.payload->>'room_id' = e.payload->>'room_id' AND p.created_at > co.created_at AND p.created_at < e.created_at)"""


# Repairs. A job sent back by the manager is a new row (redo) and its time starts again; the old row is not counted as fixed.
REPAIRS = """
SELECT count(*) FILTER (WHERE created_at >= :a AND created_at < :b AND NOT redo) AS reported,
       count(*) FILTER (WHERE done) AS fixed,
       sum(extract(epoch FROM fixed_at - created_at) / 60) FILTER (WHERE done) AS mins
FROM (SELECT *, coalesce(fixed_at >= :a AND fixed_at < :b AND outcome IS DISTINCT FROM 'not_fixed', false) AS done
      FROM repairs WHERE hotel_id = :h) p"""

# One row per maintenance person, for the jobs they fixed in the day. Jobs the manager closed without them are left out.
FIXERS = """
SELECT s.display_name AS name, count(*) AS fixed,
       sum(extract(epoch FROM p.started_at - p.assigned_at) / 60) AS wait, count(p.started_at - p.assigned_at) AS waited,
       sum(extract(epoch FROM p.fixed_at - p.started_at) / 60) AS mins, count(p.started_at) AS timed,
       count(*) FILTER (WHERE p.outcome = 'good') AS good, count(*) FILTER (WHERE p.outcome = 'not_fixed') AS sent_back
FROM repairs p JOIN staff s ON s.hotel_id = p.hotel_id AND s.id = p.staff_id
WHERE p.hotel_id = :h AND p.fixed_at >= :a AND p.fixed_at < :b AND p.outcome IS DISTINCT FROM 'closed'
GROUP BY s.id, s.display_name ORDER BY 1"""


class Num(BaseModel):
    value: float | int | None
    formula: str


class CleanerRow(BaseModel):
    name: str
    cleanings_finished: int
    avg_cleaning_minutes: float | None
    inspections_failed: int
    inspections_passed: int
    pass_rate: float | None
    rooms_per_hour: float | None


class FixerRow(BaseModel):
    name: str
    repairs_fixed: int
    avg_wait_minutes: float | None  # from the manager's Assign to Start
    avg_fix_minutes: float | None  # from Start to Fixed
    good_work: int
    sent_back: int


class DailyReport(BaseModel):
    date: datetime.date
    today: datetime.date  # on the hotel's clock: the last day the screen lets you choose
    time_zone: str
    numbers: dict[str, Num]
    cleaners: list[CleanerRow]
    maintenance: list[FixerRow]


def avg(total, n):
    return None if not n else round(float(total) / n, 1)


def pct(part, whole):
    return None if not whole else round(100 * part / whole, 1)


READER = Depends(require("manager", "supervisor"))


def asked_day(date: datetime.date | None = None, me: Me = READER) -> datetime.date | None:
    """From the year 2000 until today on the hotel's clock."""
    if date and date < datetime.date(2000, 1, 1):
        raise fail(400, "BAD_INPUT", "Choose a day from the year 2000 until today.")
    if date:
        with hotel_tx(me.hotel_id) as c:
            if date > c.execute(text(WINDOW), {"h": me.hotel_id, "d": None}).one().today:
                raise fail(400, "FUTURE_DATE", "Choose today or an earlier date.")
    return date


@router.get("/reports/daily")
def daily(date: datetime.date | None = Depends(asked_day), me: Me = READER) -> DailyReport:
    with hotel_tx(me.hotel_id) as c:
        w = c.execute(text(WINDOW), {"h": me.hotel_id, "d": date}).one()
        p = {"h": me.hotel_id, "a": w.a, "b": w.b}
        n = dict(c.execute(text(COUNTS), p).all())
        people = c.execute(text(CLEANERS), p).all()
        turns = c.execute(text(TURNOVERS), p).all()
        x = c.execute(text(EXTRAS), p).one()
        rep = c.execute(text(REPAIRS), p).one()
        fixers = c.execute(text(FIXERS), p).all()
    done, ok, bad = n.get("cleaning_done", 0), n.get("inspection_passed", 0), n.get("inspection_failed", 0)
    turned = [t.mins for t in turns]
    numbers = {
        "cleanings_finished": Num(value=done, formula="count of Finish presses (cleaning_done)"),
        "avg_cleaning_minutes": Num(value=avg(sum(r.mins or 0 for r in people), sum(r.timed for r in people)),
                                    formula="average of (Finish time - newest Start time of the same task)"),
        "avg_stayover_minutes": Num(value=avg(x.stay_mins, x.stay_n), formula="average cleaning minutes of stay-over rooms (guest stays on); old Finishes saved without a type are left out"),
        "avg_departure_minutes": Num(value=avg(x.dep_mins, x.dep_n), formula="average cleaning minutes of departure rooms (guest left); old Finishes saved without a type are left out"),
        "inspections_passed": Num(value=ok, formula="count of Pass (inspection_passed)"),
        "inspections_failed": Num(value=bad, formula="count of Fail (inspection_failed)"),
        "pass_rate": Num(value=pct(ok, ok + bad), formula="Pass / (Pass + Fail) x 100"),
        "first_time_pass_rate": Num(value=pct(x.first_pass, ok), formula="Passes with no Fail of the same cleaning before them / all Passes x 100"),
        "rework_rate": Num(value=pct(bad, done), formula="Fail / cleanings finished x 100 (a Fail today of a cleaning finished yesterday counts, so it can pass 100)"),
        "rooms_ready": Num(value=n.get("room_ready", 0), formula="count of times a room was set Ready (room_ready); a room set Ready twice counts twice"),
        "checkout_to_ready_minutes": Num(value=avg(sum(turned), len(turned)),
                                         formula="average of (Ready time - newest checkout time of the same room)"),
        "late_rooms": Num(value=sum(t.late for t in turns),
                          formula="rooms set Ready after the next guest's arrival time"),
        "green_skips": Num(value=x.green, formula="rooms whose guest chose to skip cleaning (green option), even if they undid it later"),
        "minibar_items": Num(value=x.minibar, formula="minibar items the cleaners logged at Finish, added up"),
        "items_found": Num(value=n.get("item_found", 0), formula="count of found items logged (item_found)"),
        "items_returned": Num(value=n.get("item_returned", 0), formula="count of items given back (item_returned)"),
        "items_disposed": Num(value=n.get("item_disposed", 0), formula="count of items disposed (item_disposed)"),
        "repairs_reported": Num(value=rep.reported, formula="count of problems reported (a job sent back is not counted again)"),
        "repairs_fixed": Num(value=rep.fixed, formula="count of repairs fixed; a repair the manager sent back as not fixed is left out"),
        "avg_repair_minutes": Num(value=avg(rep.mins, rep.fixed),
                                  formula="average of (Fixed time - reported time); a job sent back counts from when it was sent back"),
    }  # fmt: skip
    cleaners = [CleanerRow(name=r.name, cleanings_finished=r.done, avg_cleaning_minutes=avg(r.mins, r.timed),
                           inspections_failed=r.fails, inspections_passed=r.passes,
                           pass_rate=pct(r.passes, r.passes + r.fails),
                           rooms_per_hour=None if not r.mins else round(60 * r.timed / float(r.mins), 1)) for r in people]  # fmt: skip
    maintenance = [FixerRow(name=f.name, repairs_fixed=f.fixed, avg_wait_minutes=avg(f.wait, f.waited),
                            avg_fix_minutes=avg(f.mins, f.timed), good_work=f.good, sent_back=f.sent_back) for f in fixers]  # fmt: skip
    return DailyReport(date=w.day, today=w.today, time_zone=w.tz, numbers=numbers, cleaners=cleaners, maintenance=maintenance)


@router.get("/reports/week")
def week(date: datetime.date | None = Depends(asked_day), me: Me = READER) -> list[DailyReport]:
    """The 7 hotel days ending on date (default today), oldest first: the daily report once per day."""
    last = daily(date, me).date
    return [daily(last - datetime.timedelta(days=i), me) for i in range(6, -1, -1)]
