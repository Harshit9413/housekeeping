"""Green option and minibar use.

rooms.green_on: the hotel day a stay-over guest chose "skip cleaning today" (QR page). It only counts while it is today,
  so no night job clears it. Checkout clears it.
minibar_uses: what the cleaner saw used at Finish. The front desk decides once: charged or waived (not charged).
Rows are never deleted by the app; only outcome, decided_at and decided_by can change.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-17

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0018'
down_revision: Union[str, Sequence[str], None] = '0017'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002
ITEMS = "'water', 'soft_drink', 'juice', 'beer', 'snack', 'chocolate'"  # db.models.MINIBAR_ITEMS


def audit() -> list:  # same as 0017
    return [
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    ]


def wall(table: str, update_cols: str) -> None:  # same as 0017
    op.create_index(op.f(f'ix_{table}_hotel_id'), table, ['hotel_id'], unique=False)
    op.execute(f"GRANT SELECT, INSERT, UPDATE ({update_cols}, updated_at, updated_by) ON {table} TO hk_app")  # no DELETE
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON {table} USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def upgrade() -> None:
    op.add_column('rooms', sa.Column('green_on', sa.Date(), nullable=True))  # hk_app already may UPDATE rooms (0003)
    op.create_table('minibar_uses',
    sa.Column('room_id', sa.Uuid(), nullable=False),
    sa.Column('task_id', sa.Uuid(), nullable=False),
    sa.Column('item', sa.String(), nullable=False),
    sa.Column('qty', sa.SmallInteger(), nullable=False),
    sa.Column('cleaning_type', sa.String(), nullable=False),
    sa.Column('outcome', sa.String(), nullable=True),  # NULL = the front desk has not decided yet
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('decided_by', sa.String(), nullable=True),
    *audit(),
    sa.CheckConstraint(f"item IN ({ITEMS})", name=op.f('ck_minibar_uses_item')),
    sa.CheckConstraint("qty BETWEEN 1 AND 20", name=op.f('ck_minibar_uses_qty')),
    sa.CheckConstraint("cleaning_type IN ('stayover', 'departure')", name=op.f('ck_minibar_uses_cleaning_type')),
    sa.CheckConstraint("outcome IN ('charged', 'waived')", name=op.f('ck_minibar_uses_outcome')),
    sa.CheckConstraint("(outcome IS NULL) = (decided_at IS NULL) AND (outcome IS NULL) = (decided_by IS NULL)",
                       name=op.f('ck_minibar_uses_decided')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_minibar_uses_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'task_id'], ['tasks.hotel_id', 'tasks.id'], name=op.f('fk_minibar_uses_hotel_id_task_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_minibar_uses_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_minibar_uses')),
    sa.UniqueConstraint('hotel_id', 'task_id', 'item', name=op.f('uq_minibar_uses_hotel_id_task_id_item')),
    )
    op.create_index('ix_minibar_uses_open', 'minibar_uses', ['hotel_id'], postgresql_where=sa.text("outcome IS NULL"))
    wall('minibar_uses', "outcome, decided_at, decided_by")


def downgrade() -> None:
    op.drop_table('minibar_uses')  # DELETES ALL MINIBAR RECORDS
    op.drop_column('rooms', 'green_on')
