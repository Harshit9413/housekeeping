"""rooms (P1-T07): room list with its hotel wall

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def upgrade() -> None:
    op.create_table('rooms',
    sa.Column('number', sa.String(), nullable=False),
    sa.Column('floor', sa.Integer(), nullable=False),
    sa.Column('room_type', sa.String(), server_default='standard', nullable=False),
    sa.Column('pms_room_ref', sa.String(), nullable=True),
    sa.Column('version', sa.Integer(), server_default='1', nullable=False),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("number <> '' AND number = btrim(number)", name=op.f('ck_rooms_number')),
    sa.CheckConstraint('version >= 1', name=op.f('ck_rooms_version')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_rooms_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_rooms')),
    sa.UniqueConstraint('hotel_id', 'id', name=op.f('uq_rooms_hotel_id_id')),
    sa.UniqueConstraint('hotel_id', 'number', name=op.f('uq_rooms_hotel_id_number'))
    )
    op.create_index(op.f('ix_rooms_hotel_id'), 'rooms', ['hotel_id'], unique=False)
    # Hotel wall, as in 0002. The app gets no DELETE: rooms are kept for history (a retire flag comes in P2-T08).
    op.execute("GRANT SELECT, INSERT, UPDATE ON rooms TO hk_app")
    op.execute("ALTER TABLE rooms ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE rooms FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON rooms USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def downgrade() -> None:
    op.drop_table('rooms')  # DELETES ALL ROOMS; also drops its policy and grants
