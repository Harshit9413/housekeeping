import os
from contextlib import contextmanager
from functools import cache

from sqlalchemy import Connection, Engine, create_engine, text


@cache
def engine() -> Engine:
    """One database engine per process. Made on first use, so tests can set DATABASE_URL first.

    With no DATABASE_URL, the empty host makes psycopg read PGHOST, PGUSER, PGPASSWORD, PGDATABASE.
    The app logs in as hk_app, so row-level security (the hotel wall) applies to it (DATA_MODEL §6).
    """
    # hide_parameters: a failed query never prints its values (a PIN, an email) in the error (ISS-021).
    return create_engine(os.environ.get("DATABASE_URL", "postgresql+psycopg://"), pool_pre_ping=True, hide_parameters=True)


def set_hotel(c: Connection, hotel_id) -> None:
    """Same as SET LOCAL app.hotel_id: only this hotel's rows are seen until the transaction ends.

    No hotel (None) means no rows at all.
    """
    c.execute(text("SELECT set_config('app.hotel_id', :h, true)"), {"h": str(hotel_id) if hotel_id else ""})


@contextmanager
def hotel_tx(hotel_id):
    """A transaction that sees only one hotel. Use it for every query once the hotel is known."""
    with engine().begin() as c:
        set_hotel(c, hotel_id)
        yield c
