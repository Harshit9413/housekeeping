"""Linen and laundry (missing feature for a running hotel).

linens: one row per linen type per hotel, with par level and clean/dirty stock.
laundry_movements: one add-only row per stock change (dirty collected from a room,
laundry washed back to clean, restock added). Rows are never deleted; stock is
recomputed from movements plus the clean/dirty columns on linens.
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0019'
down_revision: Union[str, Sequence[str], None] = '0018'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"
LINEN_TYPES = "'sheets', 'pillowcases', 'bath_towels', 'hand_towels', 'washcloths', 'bath_mats', 'duvet_covers'"
DIRECTIONS = "'dirty_collected', 'washed', 'restocked'"


def audit() -> list:
    return [
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    ]


def wall(table: str, update_cols: str) -> None:
    op.create_index(op.f(f'ix_{table}_hotel_id'), table, ['hotel_id'], unique=False)
    op.execute(f"GRANT SELECT, INSERT, UPDATE ({update_cols}, updated_at, updated_by) ON {table} TO hk_app")  # no DELETE
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON {table} USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def upgrade() -> None:
    op.create_table('linens',
    sa.Column('linen_type', sa.String(), nullable=False),
    sa.Column('par_level_per_room', sa.SmallInteger(), nullable=False, server_default='1'),
    sa.Column('current_stock_clean', sa.Integer(), nullable=False, server_default='0'),
    sa.Column('current_stock_dirty', sa.Integer(), nullable=False, server_default='0'),
    *audit(),
    sa.CheckConstraint(f"linen_type IN ({LINEN_TYPES})", name=op.f('ck_linens_linen_type')),
    sa.CheckConstraint("par_level_per_room > 0", name=op.f('ck_linens_par_level')),
    sa.CheckConstraint("current_stock_clean >= 0", name=op.f('ck_linens_clean_stock')),
    sa.CheckConstraint("current_stock_dirty >= 0", name=op.f('ck_linens_dirty_stock')),
    sa.PrimaryKeyConstraint('hotel_id', 'linen_type', name=op.f('pk_linens')),
    )
    wall('linens', "par_level_per_room, current_stock_clean, current_stock_dirty")

    op.create_table('laundry_movements',
    sa.Column('linen_type', sa.String(), nullable=False),
    sa.Column('qty', sa.Integer(), nullable=False),
    sa.Column('direction', sa.String(), nullable=False),
    sa.Column('room_id', sa.Uuid(), nullable=True),
    *audit(),
    sa.CheckConstraint(f"linen_type IN ({LINEN_TYPES})", name=op.f('ck_laundry_movements_linen_type')),
    sa.CheckConstraint("qty > 0", name=op.f('ck_laundry_movements_qty')),
    sa.CheckConstraint(f"direction IN ({DIRECTIONS})", name=op.f('ck_laundry_movements_direction')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_laundry_movements_hotel_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_laundry_movements_hotel_id_room_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_laundry_movements')),
    )
    wall('laundry_movements', "qty, direction, room_id")


def downgrade() -> None:
    op.drop_table('laundry_movements')
    op.drop_table('linens')
