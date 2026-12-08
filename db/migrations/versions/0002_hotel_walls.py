"""hotel walls: app role hk_app + row-level security (P1-T06, DATA_MODEL §6)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08

"""
from typing import Sequence, Union

from alembic import op

revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tables and the column that names the hotel. A new hotel table must be added in its own migration
# the same way; tests/test_rls.py fails if one is missing.
WALLS = {"hotels": "id", "roles": "hotel_id", "users": "hotel_id", "staff": "hotel_id",
         "shifts": "hotel_id", "audit_log": "hotel_id"}
# The app may only read and add audit rows (append-only, DATA_MODEL §2 rule 3).
# Hotels are made by the owner (seed); the app may only read and change its own.
RIGHTS = {"audit_log": "SELECT, INSERT", "hotels": "SELECT, UPDATE"}
# No hotel set (or an empty one after SET LOCAL ends) means NULL, so no row matches.
CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"


def upgrade() -> None:
    # A role belongs to the whole server, so it may already exist (it is kept on downgrade).
    # The password is set by db/migrations/env.py from HK_APP_PASSWORD.
    op.execute("""DO $$ BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hk_app') THEN
            CREATE ROLE hk_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
        END IF; END $$""")
    op.execute("GRANT USAGE ON SCHEMA public TO hk_app")
    for table, col in WALLS.items():
        op.execute(f"GRANT {RIGHTS.get(table, 'SELECT, INSERT, UPDATE, DELETE')} ON {table} TO hk_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"CREATE POLICY hotel_wall ON {table} USING ({col} = {CURRENT}) WITH CHECK ({col} = {CURRENT})")

    # Login looks up a user before the hotel is known (D-010 note). These two run as the owner
    # and give back only the hotel id; the app then sets it and reads through the wall as usual.
    for name, arg, where in (("hotel_of_user", "p_user uuid", "id = p_user"),
                             ("hotel_of_email", "p_email text", "lower(email) = lower(p_email)")):
        op.execute(f"""CREATE FUNCTION {name}({arg}) RETURNS uuid
            LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
            AS $$ SELECT hotel_id FROM users WHERE {where} AND is_active $$""")
        op.execute(f"REVOKE ALL ON FUNCTION {name} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {name} TO hk_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION hotel_of_email")
    op.execute("DROP FUNCTION hotel_of_user")
    for table in WALLS:
        op.execute(f"DROP POLICY hotel_wall ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON {table} FROM hk_app")
    op.execute("REVOKE USAGE ON SCHEMA public FROM hk_app")
