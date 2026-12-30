"""Repairs: a cleaner reports, a free maintenance person gets the job, they fix it and take a photo,
agent #6 writes advice on the photo (fake AI only), the supervisor or the manager checks it."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from db import hotel_tx
from db.jobs import add_job, run_one
from db.photos import photo_path

from tests.conftest import owner
from tests.test_auth import add, client, hotel, login, pin_login  # noqa: F401 (fixture)
from tests.test_orchestrator import empty_queue  # noqa: F401 (fixture)
from tests.test_photos import jpeg, rows
from tests.test_guest_requests_api import ask, token
from tests.test_tasks_api import API, checkout, cleaner, damage, fixer, h, other_hotel  # noqa: F401 (fixture)
from worker.agents import a06_repair_check


@pytest.fixture
def m(h):  # noqa: F811
    """h plus two maintenance people who can log in: "fix1" (the maintenance user) and "fix2"."""
    with owner().begin() as c:
        role = c.execute(text("SELECT role_id FROM users WHERE id = :u"), {"u": h["maintenance"]}).scalar_one()
        pin = c.execute(text("SELECT pin_hash FROM users WHERE id = :u"), {"u": h["maintenance"]}).scalar_one()
        h["second"] = add(c, "users", hotel_id=h["id"], role_id=role, display_name="Fake second", pin_hash=pin)
        for key, user in (("fix1", "maintenance"), ("fix2", "second")):
            h[key] = add(c, "staff", hotel_id=h["id"], user_id=h[user], display_name=f"Fixer {key}", staff_kind="maintenance")
    return h


def second(m):
    cl = client()
    assert pin_login(cl, m["second"], device="phone-2").status_code == 200
    return cl


def post(cl, repair_id, what, **body):
    r = cl.post(f"{API}/repairs/{repair_id}/{what}", json=body or None)
    return r.status_code, None if r.status_code == 204 else r.json().get("code")


def photo(cl, repair_id, raw=None):
    return cl.put(f"{API}/repairs/{repair_id}/photos/fixed", content=raw or jpeg((64, 48)), headers={"Content-Type": "image/jpeg"})


def finish(cl, repair_id):
    """The photo, then Fixed."""
    assert photo(cl, repair_id).status_code == 201
    return post(cl, repair_id, "fixed")


def ai_check():
    return run_one({"repair.check": a06_repair_check.run}, ["repair.check"])


AGENT6 = "SELECT status, output->>'outcome', output->>'result' FROM agent_runs WHERE hotel_id = :h AND agent_name = 'agent:#6' ORDER BY started_at"
OK = (204, None)
WRONG = (409, "WRONG_STATE")


def repair_done_events(m):
    with owner().connect() as c:
        return c.execute(text("SELECT count(*) FROM events_outbox WHERE hotel_id = :h AND event_name = 'repair_done'"),
                         {"h": m["id"]}).scalar()  # fmt: skip


def report_of(boss):
    r = boss.get(f"{API}/reports/daily")
    assert r.status_code == 200, r.text
    return {k: r.json()["numbers"][k]["value"] for k in ("repairs_reported", "repairs_fixed", "avg_repair_minutes")}, r.json()["maintenance"]


def test_full_flow_cleaner_maintenance_supervisor_report(m):
    checkout(m, "101")
    assert damage(cleaner(m), m, "101", "smashed").status_code == 204
    boss, fix = login(m["manager"]), fixer(m)
    [job] = boss.get(f"{API}/repairs").json()
    assert (job["number"], job["item"], job["status"], job["reported_by"], job["assigned_to"]) == ("101", "smashed", "assigned", "Fake staff", "Fixer fix1")
    assert [(p["name"], p["jobs"]) for p in boss.get(f"{API}/repairs/people").json()] == [("Fixer fix1", 1), ("Fixer fix2", 0)]
    assert [j["id"] for j in fix.get(f"{API}/repairs/mine").json()] == [job["id"]]
    assert post(second(m), job["id"], "start") == (404, "NOT_FOUND")  # not their job

    assert post(fix, job["id"], "fixed") == WRONG  # Start first
    assert photo(fix, job["id"]).json()["code"] == "WRONG_STATE"
    assert post(fix, job["id"], "start") == OK
    assert post(fix, job["id"], "start") == WRONG
    assert boss.get(f"{API}/repairs").json()[0]["status"] == "fixing"
    assert post(boss, job["id"], "check", good=True) == WRONG  # not fixed yet
    assert post(fix, job["id"], "fixed") == (409, "PHOTOS_MISSING")
    assert fix.get(f"{API}/repairs/mine").json()[0]["has_photo"] is False
    assert photo(fix, job["id"]).status_code == 201
    assert fix.get(f"{API}/repairs/mine").json()[0]["has_photo"] is True
    assert post(fix, job["id"], "fixed") == OK
    assert post(fix, job["id"], "fixed") == WRONG
    assert (fix.get(f"{API}/repairs/mine").json(), boss.get(f"{API}/repairs").json()) == ([], [])

    sup = login(m["supervisor"])
    [done] = sup.get(f"{API}/repairs/fixed").json()
    assert boss.get(f"{API}/repairs/fixed").json() == [done]  # the manager can check it too
    assert (done["id"], done["fixed_by"], done["minutes"]) == (job["id"], "Fixer fix1", 0)
    assert post(sup, job["id"], "check", good=True) == OK
    assert post(boss, job["id"], "check", good=False) == WRONG  # one check only
    assert boss.get(f"{API}/repairs/fixed").json() == []

    numbers, people = report_of(boss)
    assert (numbers["repairs_reported"], numbers["repairs_fixed"]) == (1, 1)
    assert [(p["name"], p["repairs_fixed"], p["good_work"], p["sent_back"]) for p in people] == [("Fixer fix1", 1, 1, 0)]


def test_not_fixed_goes_back_to_the_same_person(m):
    boss, fix = login(m["manager"]), fixer(m)
    assert damage(m["supervisor"], m, "102", "light").status_code == 204
    first = boss.get(f"{API}/repairs").json()[0]["id"]
    assert post(boss, first, "assign", staff_id=str(m["fix1"])) == OK
    assert (post(fix, first, "start"), finish(fix, first)) == (OK, OK)
    assert boss.get(f"{API}/repairs/fixed").json()[0]["reported_by"]  # a person, not the guest (null)
    assert post(boss, first, "check", good=False) == OK
    [again] = fix.get(f"{API}/repairs/mine").json()
    assert (again["id"] != first, again["item"], again["redo"], again["status"]) == (True, "light", True, "assigned")
    assert again["reported_by"]  # a person sent it back: the screen must not say "the guest"
    numbers, people = report_of(boss)
    assert (numbers["repairs_reported"], numbers["repairs_fixed"]) == (1, 0)  # the same problem, still not fixed
    assert [(p["name"], p["good_work"], p["sent_back"]) for p in people] == [("Fixer fix1", 0, 1)]


def test_room_stays_closed_until_the_last_blocking_repair_is_fixed(m):
    boss, fix = login(m["manager"]), fixer(m)
    for item in ("leak", "electrical"):
        assert damage(m["manager"], m, "101", item).status_code == 204
    ids = [j["id"] for j in boss.get(f"{API}/repairs").json()]
    for n, i in enumerate(ids):
        assert post(boss, i, "assign", staff_id=str(m["fix1"])) == OK
        assert (post(fix, i, "start"), finish(fix, i)) == (OK, OK)
        assert repair_done_events(m) == n


def test_give_the_job_to_another_person(m):
    boss, fix = login(m["manager"]), fixer(m)
    assert damage(m["manager"], m, "101").status_code == 204
    i = boss.get(f"{API}/repairs").json()[0]["id"]
    assert post(boss, i, "assign", staff_id=str(m["fix1"])) == OK
    assert post(fix, i, "start") == OK
    assert post(boss, i, "assign", staff_id=str(m["fix2"])) == OK
    assert post(fix, i, "fixed") == (404, "NOT_FOUND")
    assert second(m).get(f"{API}/repairs/mine").json()[0]["status"] == "assigned"  # the clock starts again
    with owner().connect() as c:
        a_cleaner = c.execute(text("SELECT id FROM staff WHERE user_id = :u"), {"u": m["staff"]}).scalar_one()
    assert post(boss, i, "assign", staff_id=str(a_cleaner)) == (404, "NOT_FOUND")  # maintenance people only


def test_what_the_guest_wrote_stays_when_a_job_is_sent_back(m):
    boss, fix = login(m["manager"]), fixer(m)
    assert ask(token(m, "102"), "something_broken", details="The tap drips").status_code == 201
    first = boss.get(f"{API}/repairs").json()[0]["id"]
    assert post(boss, first, "assign", staff_id=str(m["fix1"])) == OK
    assert (post(fix, first, "start"), finish(fix, first)) == (OK, OK)
    assert boss.get(f"{API}/repairs/fixed").json()[0]["details"] == "The tap drips"
    assert post(boss, first, "check", good=False) == OK
    [again] = fix.get(f"{API}/repairs/mine").json()
    assert (again["id"] != first, again["redo"], again["details"]) == (True, True, "The tap drips")


def holders(boss):
    return {j["number"]: j["assigned_to"] for j in boss.get(f"{API}/repairs").json()}


def test_free_people_get_new_repairs_and_the_rest_wait(m):
    other_hotel()
    boss, fix, two = login(m["manager"]), fixer(m), second(m)
    assert damage(m["manager"], m, "101", "leak").status_code == 204
    assert damage(m["manager"], m, "102", "leak").status_code == 204
    assert holders(boss) == {"101": "Fixer fix1", "102": "Fixer fix2"}  # one each
    assert damage(m["manager"], m, "101", "light", blocks_room=False).status_code == 204
    assert damage(m["manager"], m, "102", "light").status_code == 204
    waiting = {j["number"]: j for j in boss.get(f"{API}/repairs").json() if j["status"] == "new"}
    assert set(waiting) == {"101", "102"}  # nobody is free: both wait

    [job] = two.get(f"{API}/repairs/mine").json()
    assert (post(two, job["id"], "start"), finish(two, job["id"])) == (OK, OK)
    assert [j["id"] for j in two.get(f"{API}/repairs/mine").json()] == [waiting["102"]["id"]]  # the closed room first
    assert post(boss, waiting["102"]["id"], "assign", staff_id=str(m["fix1"])) == OK  # the manager can still change it
    assert [j["id"] for j in two.get(f"{API}/repairs/mine").json()] == [waiting["101"]["id"]]  # fix2 is free again
    assert len(fix.get(f"{API}/repairs/mine").json()) == 2


def test_closing_a_room_gives_the_next_job(m):
    boss = login(m["manager"])
    with owner().begin() as c:
        c.execute(text("UPDATE staff SET is_active = false WHERE id = :s"), {"s": m["fix2"]})
    assert damage(m["manager"], m, "101").status_code == 204
    assert damage(m["manager"], m, "102").status_code == 204
    assert holders(boss) == {"101": "Fixer fix1", "102": None}  # never a person who is switched off
    assert boss.post(f"{API}/rooms/{m['101']}/repair-done").status_code == 204
    assert holders(boss) == {"102": "Fixer fix1"}


def test_the_person_free_the_longest_is_next(m):
    boss, fix = login(m["manager"]), fixer(m)
    assert damage(m["manager"], m, "101").status_code == 204
    [job] = fix.get(f"{API}/repairs/mine").json()
    assert (post(fix, job["id"], "start"), finish(fix, job["id"])) == (OK, OK)
    assert damage(m["manager"], m, "102").status_code == 204
    assert holders(boss) == {"102": "Fixer fix2"}


def test_two_reports_at_the_same_moment_go_to_two_people(m):
    clients = [login(m["manager"]), login(m["supervisor"])]
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda x: x[0].post(f"{API}/rooms/{m[x[1]]}/damage", json={"item": "leak"}).status_code,
                              zip(clients, ("101", "102"), strict=True)))  # fmt: skip
    assert codes == [204, 204]
    assert set(holders(clients[0]).values()) == {"Fixer fix1", "Fixer fix2"}


def test_roles_and_hotel_walls(m):
    boss = login(m["manager"])
    assert damage(m["manager"], m, "101").status_code == 204
    i = boss.get(f"{API}/repairs").json()[0]["id"]
    sup, fix, stranger = login(m["supervisor"]), fixer(m), login(other_hotel()["manager"])
    assert sup.get(f"{API}/repairs").status_code == 200  # sees and checks, cannot assign
    for cl in (sup, fix, cleaner(m), login(m["front_desk"])):
        assert post(cl, i, "assign", staff_id=str(m["fix1"]))[0] == 403
        assert post(cl, i, "check", good=True)[0] == (409 if cl is sup else 403)  # not fixed yet
        assert cl.get(f"{API}/repairs/fixed").status_code == (200 if cl is sup else 403)
    for cl in (sup, boss, cleaner(m)):
        assert photo(cl, i).status_code == 403
    assert (post(boss, i, "start")[0], post(boss, i, "fixed")[0], boss.get(f"{API}/repairs/mine").status_code) == (403, 403, 403)
    assert post(stranger, i, "assign", staff_id=str(m["fix1"])) == (404, "NOT_FOUND")
    assert post(stranger, i, "check", good=True) == (404, "NOT_FOUND")
    assert stranger.get(f"{API}/repairs/people").json() == []


def fixing_job(m):
    """A repair that fix1 has started. Returns (maintenance client, repair id)."""
    assert damage(m["manager"], m, "101").status_code == 204
    fix = fixer(m)
    i = fix.get(f"{API}/repairs/mine").json()[0]["id"]
    assert post(fix, i, "start") == OK
    return fix, i


def repair_row(m):
    return rows("SELECT * FROM repairs WHERE hotel_id = :h ORDER BY created_at", m)


@pytest.mark.parametrize(("answer", "status", "result"), [
    ({"result": "fixed", "reason": "ok"}, "ok", "fixed"),
    ({"result": "not_fixed", "reason": "still_broken"}, "needs_review", "not_fixed"),
    ({"result": "unsure", "reason": "poor_quality"}, "needs_review", "unsure"),
    ({"result": "fixed", "reason": "cannot_see"}, "needs_review", "unsure"),  # fixed with a doubt is not fixed
])  # fmt: skip
def test_ai_writes_advice_and_never_changes_the_repair(m, monkeypatch, answer, status, result):
    monkeypatch.setattr(a06_repair_check, "fake_answer", lambda: answer | {"summary": "The pipe is dry."})
    fix, i = fixing_job(m)
    assert finish(fix, i) == OK
    sup = login(m["supervisor"])
    [job] = sup.get(f"{API}/repairs/fixed").json()
    assert job["ai"] is None and job["photo_id"]  # the AI check is still running
    before, room = repair_row(m), rows("SELECT * FROM rooms WHERE hotel_id = :h ORDER BY id", m)
    assert ai_check()
    assert (repair_row(m), rows("SELECT * FROM rooms WHERE hotel_id = :h ORDER BY id", m)) == (before, room)
    [job] = sup.get(f"{API}/repairs/fixed").json()
    assert (job["ai"]["outcome"], job["ai"]["result"], job["ai"]["summary"]) == ("checked", result, "The pipe is dry.")
    with hotel_tx(m["id"]) as c:
        add_job(c, m["id"], "repair.check", {"repair_id": i}, by="test")
    assert ai_check()  # a second job for the same fix is skipped
    assert rows(AGENT6, m) == [(status, "checked", result)]
    assert len(rows("SELECT 1 FROM ai_calls WHERE hotel_id = :h AND agent = 'agent:#6'", m)) == 1
    assert post(sup, i, "check", good=True) == OK  # the person decides, whatever the AI says


def test_every_fix_gets_its_own_photo_and_check(m):
    fix, i = fixing_job(m)
    assert finish(fix, i) == OK and ai_check()
    assert post(login(m["supervisor"]), i, "check", good=False) == OK
    [again] = fix.get(f"{API}/repairs/mine").json()
    assert (post(fix, again["id"], "start"), post(fix, again["id"], "fixed")) == (OK, (409, "PHOTOS_MISSING"))  # not the old photo
    assert finish(fix, again["id"]) == OK and ai_check()
    assert rows(AGENT6, m) == [("ok", "checked", "fixed")] * 2


@pytest.mark.parametrize("broken", ["bad answer", "lost file"])
def test_ai_error_is_no_guess_and_never_blocks_the_supervisor(m, monkeypatch, broken):
    fix, i = fixing_job(m)
    assert finish(fix, i) == OK
    sup = login(m["supervisor"])
    if broken == "bad answer":
        monkeypatch.setattr(a06_repair_check, "fake_answer", lambda: {"result": "approved", "reason": "ok", "summary": "x"})
    else:
        photo_path(sup.get(f"{API}/repairs/fixed").json()[0]["photo_id"]).unlink()
    assert ai_check()
    assert rows(AGENT6, m) == [("error", "ai_error", None)]
    assert sup.get(f"{API}/repairs/fixed").json()[0]["ai"]["result"] is None
    assert post(sup, i, "check", good=True) == OK


def test_who_can_send_and_see_the_repair_photo(m):
    fix, i = fixing_job(m)
    assert photo(second(m), i).status_code == 404  # not their job
    assert photo(fix, i, b"not a photo").status_code in (400, 415, 422)
    assert photo(fix, i).status_code == 201
    pid = photo(fix, i, jpeg((64, 48), "red")).json()["id"]  # a retake: the last photo counts
    assert post(fix, i, "fixed") == OK
    assert photo(fix, i).status_code in (404, 409)  # too late
    for who in ("supervisor", "manager"):
        cl = login(m[who])
        assert cl.get(f"{API}/repairs/fixed").json()[0]["photo_id"] == pid
        r = cl.get(f"{API}/photos/{pid}")
        assert (r.status_code, r.headers["content-type"]) == (200, "image/jpeg")
        assert b"SECRETNOTE" not in r.content and b"FakePhone" not in r.content
    stranger = other_hotel()
    assert login(stranger["manager"]).get(f"{API}/photos/{pid}").status_code == 404
    assert login(stranger["supervisor"]).get(f"{API}/repairs/fixed").json() == []


def test_agent_6_calls_ai_only_through_the_gateway():
    with open(a06_repair_check.__file__) as f:
        lines = [x for x in f if x.startswith(("import ", "from "))]
    assert "from worker import ai_gateway\n" in lines
    assert not [x for x in lines if any(p in x for p in ("anthropic", "openai", "subprocess", "httpx", "requests", "api"))]


@pytest.mark.parametrize(("bad", "rule"), [
    ({"item": "ghost"}, "ck_repairs_item"), ({"outcome": "good"}, "ck_repairs_checked"),
    ({"outcome": "good", "checked_at": "now"}, "ck_repairs_fixed_first"), ({"started_at": "now"}, "ck_repairs_started_by"),
    ({"outcome": "great", "checked_at": "now", "fixed_at": "now"}, "ck_repairs_outcome"),
])  # fmt: skip
def test_database_refuses_impossible_repairs(m, bad, rule):
    with owner().connect() as c, pytest.raises(IntegrityError, match=rule):
        add(c, "repairs", **{"hotel_id": m["id"], "room_id": m["101"], "item": "leak", "blocks_room": True} | bad)
