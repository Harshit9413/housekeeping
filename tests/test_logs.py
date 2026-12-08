import json

import structlog
from fastapi.testclient import TestClient

from api import main

FAKE = "Testa Fakeguest"  # fake data only


def lines(capfd) -> list[dict]:
    return [json.loads(x) for x in capfd.readouterr().out.splitlines() if x.startswith("{")]


def test_logs_have_no_guest_names(capfd):
    structlog.get_logger().info(
        "check_in",
        guest_name=FAKE,
        guest={"name": FAKE, "email": "testa@example.test"},
        rooms=[{"guest_id": "G-123", "room": "101"}],
        pin="1234",
        password="not-a-real-one",
    )
    out = capfd.readouterr().out
    for secret in (FAKE, "testa@example.test", "G-123", "1234", "not-a-real-one"):
        assert secret not in out
    line = json.loads(out.strip())
    assert line["event"] == "check_in" and line["rooms"][0]["room"] == "101"


def test_each_request_has_one_id_in_header_and_logs(capfd):
    r = TestClient(main.app).get("/api/v1/health")
    rid = r.headers["X-Request-ID"]
    logged = [x for x in lines(capfd) if x["event"] == "request"]
    assert logged[-1]["request_id"] == rid
    assert logged[-1]["status"] == 200 and logged[-1]["path"] == "/api/v1/health"
