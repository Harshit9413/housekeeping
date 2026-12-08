import os
from functools import cache

from sqlalchemy import Engine, create_engine


@cache
def engine() -> Engine:
    """One database engine per process. Made on first use, so tests can set DATABASE_URL first.

    With no DATABASE_URL, the empty host makes psycopg read PGHOST, PGUSER, PGPASSWORD, PGDATABASE.
    """
    return create_engine(os.environ.get("DATABASE_URL", "postgresql+psycopg://"), pool_pre_ping=True)
