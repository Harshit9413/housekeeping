"""All backend tests use a real throwaway PostgreSQL (testcontainers), same image as docker-compose.yml."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer


@pytest.fixture(scope="session")
def alembic_cfg() -> Config:
    return Config(toml_file=Path(__file__).parents[1] / "pyproject.toml")


@pytest.fixture(scope="session", autouse=True)
def database(alembic_cfg):
    with PostgresContainer("pgvector/pgvector:0.8.7-pg18", driver="psycopg") as pg:
        os.environ["DATABASE_URL"] = pg.get_connection_url()
        command.upgrade(alembic_cfg, "head")
        yield
