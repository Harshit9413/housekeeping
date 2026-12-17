"""Guest requests by QR code.

rooms.guest_token: a random 32-hex code (122 random bits) printed as a QR sticker in the room. Never the room number.
guest_requests: towels, pillows, blanket or toiletries asked for by the guest; given to a cleaner. "Something broken"
  is not a row here: it becomes the existing repair_requested event.
hotel_of_guest_token(): finds the hotel of a token before the hotel wall is set (same pattern as 0002).
Rows are never deleted by the app; only status, staff_id and done_at can change.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0017'
down_revision: Union[str, Sequence[str], None] = '0016'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002
NEW_TOKEN = "replace(gen_random_uuid()::text, '-', '')"
FN = "hotel_of_guest_token(text)"


def audit() -> list:  # same as 0016
    return [
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    ]


def wall(table: str, update_cols: str) -> None:  # same as 0016
    op.create_index(op.f(f'ix_{table}_hotel_id'), table, ['hotel_id'], unique=False)
    op.execute(f"GRANT SELECT, INSERT, UPDATE ({update_cols}, updated_at, updated_by) ON {table} TO hk_app")  # no DELETE
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON {table} USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def upgrade() -> None:
    # Volatile default: every existing room gets its own token. hk_app already may UPDATE rooms (0003).
    op.add_column('rooms', sa.Column('guest_token', sa.String(), server_default=sa.text(NEW_TOKEN), nullable=False))
    op.create_unique_constraint(op.f('uq_rooms_guest_token'), 'rooms', ['guest_token'])
    op.create_check_constraint(op.f('ck_rooms_guest_token'), 'rooms', "guest_token ~ '^[0-9a-f]{32}$'")
    op.create_table('guest_requests',
    sa.Column('room_id', sa.Uuid(), nullable=False),
    sa.Column('item', sa.String(), nullable=False),
    sa.Column('qty', sa.SmallInteger(), nullable=False),
    sa.Column('status', sa.String(), server_default='open', nullable=False),
    sa.Column('staff_id', sa.Uuid(), nullable=True),  # NULL = not given to anyone yet (supervisor sees it)
    sa.Column('done_at', sa.DateTime(timezone=True), nullable=True),
    *audit(),
    sa.CheckConstraint("item IN ('towels', 'pillows', 'blanket', 'toiletries')", name=op.f('ck_guest_requests_item')),
    sa.CheckConstraint("qty BETWEEN 1 AND 3", name=op.f('ck_guest_requests_qty')),
    sa.CheckConstraint("status IN ('open', 'done', 'cancelled')", name=op.f('ck_guest_requests_status')),
    sa.CheckConstraint("(status = 'done') = (done_at IS NOT NULL)", name=op.f('ck_guest_requests_done')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_guest_requests_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'staff_id'], ['staff.hotel_id', 'staff.id'], name=op.f('fk_guest_requests_hotel_id_staff_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_guest_requests_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_guest_requests')),
    )
    # The database stops double taps: one open request per room and item.
    op.create_index('uq_guest_requests_one_open', 'guest_requests', ['hotel_id', 'room_id', 'item'], unique=True,
                    postgresql_where=sa.text("status = 'open'"))
    op.create_index('ix_guest_requests_hotel_id_status', 'guest_requests', ['hotel_id', 'status'])
    op.create_index('ix_guest_requests_hotel_id_room_id_created_at', 'guest_requests', ['hotel_id', 'room_id', 'created_at'])  # the per-hour count
    wall('guest_requests', "status, staff_id, done_at")
    op.execute(f"""CREATE FUNCTION {FN} RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
        AS $$ SELECT hotel_id FROM rooms WHERE guest_token = $1 $$""")
    op.execute(f"REVOKE ALL ON FUNCTION {FN} FROM PUBLIC")
    op.execute(f"GRANT EXECUTE ON FUNCTION {FN} TO hk_app")


def downgrade() -> None:
    op.execute(f"DROP FUNCTION {FN}")
    op.drop_table('guest_requests')  # DELETES ALL GUEST REQUESTS
    op.drop_constraint(op.f('ck_rooms_guest_token'), 'rooms', type_='check')
    op.drop_constraint(op.f('uq_rooms_guest_token'), 'rooms', type_='unique')
    op.drop_column('rooms', 'guest_token')  # every printed QR code stops working
