"""P2-T09 (simple POC): readiness rules R1–R6 for agent #4. Pure code, no AI (safety rules 1 and 3).

A room is ready only when every rule that is on passes. R1, R4, R5 and R6 are always on;
a hotel may switch off only R2 (photos) and R3 (inspection). The newest rule-set version is the active one.
Gathering the real facts and setting Ready come in P2-T13.
"""

import uuid

from sqlalchemy import Connection, text

RULES = ("R1", "R2", "R3", "R4", "R5", "R6")
ALWAYS_ON = {"R1", "R4", "R5", "R6"}


def check_ready(rule_set: dict, facts: dict) -> dict:
    """Ready, or Not ready + the failed rules in order. A missing or unclear fact (not exactly True) fails."""
    unknown = (set(rule_set["rules"]) | set(facts)) - set(RULES)
    if unknown:
        raise ValueError(f"unknown rule(s): {sorted(unknown)}")
    on = [r for r in RULES if r in ALWAYS_ON or rule_set["rules"].get(r, True) is not False]
    failed = [r for r in on if facts.get(r) is not True]
    return {"ready": not failed, "failed": failed, "version": rule_set["version"]}


def active_rules(c: Connection, hotel_id: uuid.UUID) -> dict:
    """The hotel's newest rule set. No rule set raises NoResultFound, so the room is never ready."""
    row = c.execute(
        text("SELECT version, rules FROM readiness_rule_sets WHERE hotel_id = :h ORDER BY version DESC LIMIT 1"),
        {"h": hotel_id},
    ).one()
    return {"version": row.version, "rules": row.rules}
