"""room states (P2-T08): occupancy, condition and 6 flags on rooms, plus the add-only room_status_history

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002
FLAGS = ('dnd', 'refused_service', 'make_up_room', 'late_checkout', 'early_arrival', 'vip')


def upgrade() -> None:
    # Existing rooms get the defaults: vacant, dirty, no flags. 'ready' is not a condition (only agent #4 decides Ready).
    op.add_column('rooms', sa.Column('occupancy', sa.String(), server_default='vacant', nullable=False))
    op.add_column('rooms', sa.Column('condition', sa.String(), server_default='dirty', nullable=False))
    for flag in FLAGS:
        op.add_column('rooms', sa.Column(flag, sa.Boolean(), server_default=sa.text('false'), nullable=False))
    op.create_check_constraint(op.f('ck_rooms_occupancy'), 'rooms',
                               "occupancy IN ('vacant', 'occupied', 'due_out', 'arrival_today')")
    op.create_check_constraint(op.f('ck_rooms_condition'), 'rooms',
                               "condition IN ('dirty', 'pickup', 'clean', 'inspected', 'out_of_order', 'out_of_service')")
    op.create_table('room_status_history',
    sa.Column('room_id', sa.Uuid(), nullable=False),
    sa.Column('from_condition', sa.String(), nullable=False),
    sa.Column('to_condition', sa.String(), nullable=False),
    sa.Column('from_occupancy', sa.String(), nullable=False),
    sa.Column('to_occupancy', sa.String(), nullable=False),
    sa.Column('changed_by_type', sa.String(), nullable=False),
    sa.Column('changed_by', sa.String(), nullable=False),
    sa.Column('reason', sa.String(), nullable=False),
    sa.Column('event_id', sa.Uuid(), nullable=True),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("changed_by_type IN ('user', 'agent', 'orchestrator', 'pms')", name=op.f('ck_room_status_history_changed_by_type')),
    sa.CheckConstraint("btrim(reason) <> '' AND btrim(changed_by) <> ''", name=op.f('ck_room_status_history_not_empty')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_room_status_history_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'event_id'], ['events_outbox.hotel_id', 'events_outbox.id'], name=op.f('fk_room_status_history_hotel_id_event_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_room_status_history_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_room_status_history'))
    )
    op.create_index(op.f('ix_room_status_history_hotel_id'), 'room_status_history', ['hotel_id'], unique=False)
    # Hotel wall, as in 0002/0004/0005/0006. Add-only (DATA_MODEL §1 rule 3): the app may read and add rows, never change or delete one.
    op.execute("GRANT SELECT, INSERT ON room_status_history TO hk_app")
    op.execute("ALTER TABLE room_status_history ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE room_status_history FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON room_status_history USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def downgrade() -> None:
    op.drop_table('room_status_history')  # DELETES ALL ROOM HISTORY; also drops its policy and grants
    op.drop_constraint(op.f('ck_rooms_condition'), 'rooms', type_='check')
    op.drop_constraint(op.f('ck_rooms_occupancy'), 'rooms', type_='check')
    for flag in reversed(FLAGS):
        op.drop_column('rooms', flag)  # DELETES ROOM STATES
    op.drop_column('rooms', 'condition')
    op.drop_column('rooms', 'occupancy')
