"""All backend tests use a real throwaway PostgreSQL (testcontainers), same image as docker-compose.yml.

Migrations run as the table owner. The app code under test logs in as hk_app, so the hotel walls
(row-level security) are really in force (TEST_PLAN §3.1). Test setup uses owner() to add fake data.
"""

import os
import tempfile
from functools import cache
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from testcontainers.community.postgres import PostgresContainer

APP_PASSWORD = "fake-app-pass"


@cache
def owner():
    """The table owner: skips the hotel walls. Only for test setup and checks, never for app code."""
    return create_engine(os.environ["MIGRATE_DATABASE_URL"])


@pytest.fixture(scope="session")
def alembic_cfg() -> Config:
    return Config(toml_file=Path(__file__).parents[1] / "pyproject.toml")


@pytest.fixture(scope="session", autouse=True)
def database(alembic_cfg):
    with PostgresContainer("pgvector/pgvector:0.8.7-pg18", driver="psycopg") as pg:
        url = pg.get_connection_url()
        os.environ |= {"MIGRATE_DATABASE_URL": url, "HK_APP_PASSWORD": APP_PASSWORD, "HK_PHOTO_DIR": tempfile.mkdtemp()}
        command.upgrade(alembic_cfg, "head")
        app = make_url(url).set(username="hk_app", password=APP_PASSWORD)
        os.environ["DATABASE_URL"] = app.render_as_string(hide_password=False)
        yield pg  # tests that read the PostgreSQL log ask for this fixture
