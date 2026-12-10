"""P2-T09: readiness rules R1–R6, per hotel and versioned (simple POC). Fake data only.

check_ready() is pure code (no database, no AI). The rule sets live in the add-only readiness_rule_sets table.
Owner's choices (2026-12-10): only R2 (photos) and R3 (inspection) can be off; the newest version is the active one.
"""

import json

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, NoResultFound

from db import hotel_tx
from tests.conftest import owner
from worker.agents.a04_readiness.rules import RULES, active_rules, check_ready

ALL_ON = dict.fromkeys(RULES, True)
ALL_PASS = dict.fromkeys(RULES, True)
V1 = {"version": 1, "rules": ALL_ON}


def blocked(rule):
    assert check_ready(V1, ALL_PASS | {rule: False}) == {"ready": False, "failed": [rule], "version": 1}


def test_ready_blocked_when_R1_fails():
    blocked("R1")


def test_ready_blocked_when_R2_fails():
    blocked("R2")


def test_ready_blocked_when_R3_fails():
    blocked("R3")


def test_ready_blocked_when_R4_fails():
    blocked("R4")


def test_ready_blocked_when_R5_fails():
    blocked("R5")


def test_ready_blocked_when_R6_fails():
    blocked("R6")


def test_all_rules_pass_gives_ready():
    assert check_ready(V1, ALL_PASS) == {"ready": True, "failed": [], "version": 1}


@pytest.mark.parametrize("value", [None, "yes", "true", 1, "missing"])
def test_missing_or_unclear_fact_counts_as_failed(value):
    facts = ALL_PASS | {"R4": value}
    if value == "missing":
        del facts["R4"]
    assert check_ready(V1, facts) == {"ready": False, "failed": ["R4"], "version": 1}


def test_several_failed_rules_are_all_named_in_order():
    assert check_ready(V1, ALL_PASS | {"R5": False, "R1": False})["failed"] == ["R1", "R5"]


@pytest.mark.parametrize("bad", [{"rules": ALL_ON | {"R7": True}}, {"facts": ALL_PASS | {"R7": True}}])
def test_unknown_rule_name_is_an_error(bad):
    with pytest.raises(ValueError, match="R7"):
        check_ready({"version": 1, "rules": bad.get("rules", ALL_ON)}, bad.get("facts", ALL_PASS))


def test_rule_switched_off_is_not_checked():
    off = {"version": 3, "rules": ALL_ON | {"R2": False, "R3": False}}
    assert check_ready(off, ALL_PASS | {"R2": False, "R3": False}) == {"ready": True, "failed": [], "version": 3}


@pytest.mark.parametrize("rule", ["R1", "R4", "R5", "R6"])
def test_always_on_rule_is_checked_even_if_stored_off(rule):
    """Owner's answer 1: no hotel can make a dirty, broken or out-of-order room Ready."""
    sneaky = {"version": 1, "rules": ALL_ON | {rule: False}}
    assert check_ready(sneaky, ALL_PASS | {rule: False})["failed"] == [rule]


# ---- the add-only readiness_rule_sets table (as hk_app, inside the hotel wall) ----


@pytest.fixture
def hotels():
    """Two fresh fake hotels: (a, b)."""
    with owner().begin() as c:
        return [c.execute(text("INSERT INTO hotels (name, time_zone, created_by, updated_by) "
                               "VALUES (:n, 'Asia/Kolkata', 'test', 'test') RETURNING id"), {"n": n}).scalar_one()
                for n in ("Fake Rules Hotel A", "Fake Rules Hotel B")]  # fmt: skip


def add_rules(c, hotel_id, version, rules):
    c.execute(text("INSERT INTO readiness_rule_sets (hotel_id, version, rules, created_by, updated_by) "
                   "VALUES (:h, :v, CAST(:r AS jsonb), 'test', 'test')"),
              {"h": hotel_id, "v": version, "r": json.dumps(rules)})  # fmt: skip


def test_two_hotels_with_different_rules_give_different_results(hotels):
    a, b = hotels
    with hotel_tx(a) as c:
        add_rules(c, a, 1, ALL_ON)
    with hotel_tx(b) as c:
        add_rules(c, b, 1, ALL_ON | {"R2": False, "R3": False})
    facts = ALL_PASS | {"R2": False, "R3": False}  # no photos, no inspection yet
    with hotel_tx(a) as c:
        assert check_ready(active_rules(c, a), facts) == {"ready": False, "failed": ["R2", "R3"], "version": 1}
    with hotel_tx(b) as c:
        assert check_ready(active_rules(c, b), facts) == {"ready": True, "failed": [], "version": 1}


def test_new_version_is_a_new_row_and_the_old_one_stays(hotels):
    a, _ = hotels
    with hotel_tx(a) as c:
        add_rules(c, a, 1, ALL_ON)
        add_rules(c, a, 2, ALL_ON | {"R3": False})
    with hotel_tx(a) as c:
        assert active_rules(c, a) == {"version": 2, "rules": ALL_ON | {"R3": False}}
        assert check_ready(active_rules(c, a), ALL_PASS | {"R3": False})["version"] == 2
        old = c.execute(text("SELECT rules FROM readiness_rule_sets WHERE version = 1")).scalar_one()
        assert old == ALL_ON


def test_hotel_with_no_rule_set_is_never_ready(hotels):
    a, _ = hotels
    with pytest.raises(NoResultFound), hotel_tx(a) as c:
        active_rules(c, a)


def test_same_version_twice_is_refused(hotels):
    a, _ = hotels
    with pytest.raises(DBAPIError, match="uq_readiness_rule_sets_hotel_id_version"), hotel_tx(a) as c:
        add_rules(c, a, 1, ALL_ON)
        add_rules(c, a, 1, ALL_ON)


@pytest.mark.parametrize("sql", ["UPDATE readiness_rule_sets SET version = 9", "DELETE FROM readiness_rule_sets",
                                 "TRUNCATE readiness_rule_sets"])
def test_app_cannot_change_or_delete_a_rule_set(hotels, sql):
    a, _ = hotels
    with hotel_tx(a) as c:
        add_rules(c, a, 1, ALL_ON)
    with pytest.raises(DBAPIError, match="permission denied"), hotel_tx(a) as c:
        c.execute(text(sql))


@pytest.mark.parametrize(
    "rules",
    [
        ALL_ON | {"R1": False},  # always-on rule switched off
        ALL_ON | {"R6": False},
        {k: v for k, v in ALL_ON.items() if k != "R6"},  # a rule missing
        {k: v for k, v in ALL_ON.items() if k != "R2"},  # an R2/R3 switch missing (QA F-1)
        {k: v for k, v in ALL_ON.items() if k != "R3"},
        ALL_ON | {"R7": True},  # unknown rule
        ALL_ON | {"R2": "yes"},  # not true/false
        ["R1", "R2"],  # not an object
    ],
)
def test_bad_rule_set_is_refused_by_the_database(hotels, rules):
    a, _ = hotels
    with pytest.raises(DBAPIError, match="ck_readiness_rule_sets_rules"), hotel_tx(a) as c:
        add_rules(c, a, 1, rules)


def test_version_starts_at_1(hotels):
    a, _ = hotels
    with pytest.raises(DBAPIError, match="ck_readiness_rule_sets_version"), hotel_tx(a) as c:
        add_rules(c, a, 0, ALL_ON)
