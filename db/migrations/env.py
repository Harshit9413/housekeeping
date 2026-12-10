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
with (create_engine(url, hide_parameters=True) if url else engine()).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
        password = os.environ.get("HK_APP_PASSWORD")
        if password and connection.execute(text("SELECT 1 FROM pg_roles WHERE rolname = 'hk_app'")).first():
            # ISS-021: hash on our side first, like psql's \password, so the plain password never
            # reaches the database or its log. The hash is base64 text: it has no quote marks.
            pgconn = connection.connection.driver_connection.pgconn
            hashed = pgconn.encrypt_password(password.encode(), b"hk_app", b"scram-sha-256").decode()
            try:
                connection.exec_driver_sql(f"ALTER ROLE hk_app PASSWORD '{hashed}'")
            except Exception:
                raise RuntimeError("could not set hk_app password (check the migration login's rights)") from None
