from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from api import main


def test_health_says_ok_when_database_answers():
    r = TestClient(main.app).get("/api/v1/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health_says_503_when_database_is_down(monkeypatch, capfd):
    dead = create_engine("postgresql+psycopg://nobody@127.0.0.1:1/none")
    monkeypatch.setattr(main, "engine", lambda: dead)
    r = TestClient(main.app).get("/api/v1/health")
    assert r.status_code == 503
    assert r.json() == {"status": "db_down"}
    # The warning inside the route carries the same request ID as the header.
    assert f'"event": "health_db_down", "request_id": "{r.headers["X-Request-ID"]}"' in capfd.readouterr().out
