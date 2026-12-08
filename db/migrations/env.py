"""Alembic runs migrations through db.engine() (DATABASE_URL, or the PG* variables)."""

from alembic import context

from db import engine
from db.models import Base

with engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
