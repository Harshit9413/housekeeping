"""Alembic runs migrations as the table owner.

The owner login comes from MIGRATE_DATABASE_URL, or else db.engine() (DATABASE_URL, or the PG* variables).
After the migrations it sets the app login's password from HK_APP_PASSWORD, so it always matches .env.
"""

import os

from alembic import context
from sqlalchemy import create_engine, text

from db import engine
from db.models import Base

url = os.environ.get("MIGRATE_DATABASE_URL")
with (create_engine(url) if url else engine()).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
        password = os.environ.get("HK_APP_PASSWORD")
        if password and connection.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'hk_app'")).first():
            # format(%L) quotes the password safely inside the database.
            sql = connection.execute(text("SELECT format('ALTER ROLE hk_app PASSWORD %L', CAST(:p AS text))"), {"p": password})
            connection.exec_driver_sql(sql.scalar_one())
