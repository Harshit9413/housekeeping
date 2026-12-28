"""Repairs: one row per problem in a room, given to a maintenance person and checked by the manager.

Until now a repair was only a pair of events (repair_requested, repair_done), so nobody could be given the job.
The events stay: agents #2 and #4 still read them. Repairs that are open today are copied in from the events.
Rows are never deleted by the app.

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0020'
down_revision: Union[str, Sequence[str], None] = '0019'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002
ITEMS = "'leak', 'light', 'smashed', 'broken_furniture', 'electrical', 'bathroom_fixture', 'window_or_door', 'appliance', 'stain_or_tear', 'other'"


def upgrade() -> None:
    op.create_table('repairs',
    sa.Column('room_id', sa.Uuid(), nullable=False),
    sa.Column('item', sa.String(), nullable=False),
    sa.Column('blocks_room', sa.Boolean(), nullable=False),
    sa.Column('redo', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('staff_id', sa.Uuid(), nullable=True),  # NULL = not given to anyone yet
    sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('fixed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('outcome', sa.String(), nullable=True),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint(f"item IN ({ITEMS})", name=op.f('ck_repairs_item')),
    sa.CheckConstraint("outcome IN ('good', 'not_fixed', 'closed')", name=op.f('ck_repairs_outcome')),
    sa.CheckConstraint("(outcome IS NULL) = (checked_at IS NULL)", name=op.f('ck_repairs_checked')),
    sa.CheckConstraint("checked_at IS NULL OR fixed_at IS NOT NULL", name=op.f('ck_repairs_fixed_first')),
    sa.CheckConstraint("started_at IS NULL OR staff_id IS NOT NULL", name=op.f('ck_repairs_started_by')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_repairs_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'staff_id'], ['staff.hotel_id', 'staff.id'], name=op.f('fk_repairs_hotel_id_staff_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_repairs_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_repairs')),
    )
    op.create_index('uq_repairs_one_open', 'repairs', ['hotel_id', 'room_id', 'item', 'blocks_room'], unique=True,
                    postgresql_where=sa.text("fixed_at IS NULL"))
    op.create_index('ix_repairs_hotel_id_fixed_at', 'repairs', ['hotel_id', 'fixed_at'])
    op.create_index(op.f('ix_repairs_hotel_id'), 'repairs', ['hotel_id'], unique=False)

    # Copy the open repairs of every hotel: a report with no repair_done of the same room after it (as agent #4).
    # row_security off: if this login could not see every hotel, fail loudly instead of copying nothing.
    op.execute("SET LOCAL row_security = off")
    op.execute(f"""
        INSERT INTO repairs (hotel_id, room_id, item, blocks_room, created_at, created_by, updated_by)
        SELECT e.hotel_id, r.id, CASE WHEN e.payload->>'item' IN ({ITEMS}) THEN e.payload->>'item' ELSE 'other' END,
               e.payload->>'blocks_room' IS DISTINCT FROM 'false', e.created_at, e.created_by, 'migration 0020'
        FROM events_outbox e JOIN rooms r ON r.hotel_id = e.hotel_id AND r.id::text = e.payload->>'room_id'
        WHERE e.event_name = 'repair_requested' AND NOT EXISTS (
          SELECT 1 FROM events_outbox d WHERE d.hotel_id = e.hotel_id AND d.event_name = 'repair_done'
          AND d.payload->>'room_id' = e.payload->>'room_id' AND (d.created_at, d.id) > (e.created_at, e.id))
        ORDER BY e.created_at, e.id
        ON CONFLICT DO NOTHING""")
    op.execute("SET LOCAL row_security = on")

    op.execute("GRANT SELECT, INSERT, UPDATE (staff_id, assigned_at, started_at, fixed_at, checked_at, outcome, updated_at, updated_by) "
               "ON repairs TO hk_app")  # no DELETE
    op.execute("ALTER TABLE repairs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE repairs FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON repairs USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def downgrade() -> None:
    op.drop_table('repairs')
