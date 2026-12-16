"""Lost & Found: lost_items, loss_reports, and item photos.

lost_items: one row per found item. A return needs two different people (requester and approver) and an ID check.
  Disposal only after hold_until. Never an ID image, never a guest name: guest_ref is the PMS reservation reference.
loss_reports: a guest says "I lost something". Matched to a lost item by simple rules (no AI), in code.
photos: a photo now belongs to a task OR a lost item (slot 'item'), never both.
Rows are never deleted by the app; only the columns that change during the item's life can be updated.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0016'
down_revision: Union[str, Sequence[str], None] = '0015'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002
CATEGORY = "category IN ('electronics', 'jewellery', 'money', 'documents', 'clothing', 'keys', 'other')"
OLD_SLOT = "slot IN ('bed', 'bathroom', 'mirror', 'floor', 'overview')"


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
    op.create_table('lost_items',
    sa.Column('room_id', sa.Uuid(), nullable=True),
    sa.Column('place', sa.String(), nullable=True),  # where found when not in a room, e.g. "lobby"
    sa.Column('description', sa.String(), nullable=False),
    sa.Column('category', sa.String(), nullable=False),
    sa.Column('valuable', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('storage_place', sa.String(), nullable=True),
    sa.Column('hold_until', sa.DateTime(timezone=True), nullable=False),  # set by the app: 30 days, valuable 90
    sa.Column('status', sa.String(), server_default='held', nullable=False),
    sa.Column('guest_ref', sa.String(), nullable=True),  # PMS reservation reference only, no name
    sa.Column('return_requested_by', sa.String(), nullable=True),
    sa.Column('return_requested_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id_checked', sa.Boolean(), server_default=sa.text('false'), nullable=False),  # seen, never stored
    sa.Column('return_approved_by', sa.String(), nullable=True),
    sa.Column('return_approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('returned_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('disposed_by', sa.String(), nullable=True),
    sa.Column('disposed_at', sa.DateTime(timezone=True), nullable=True),
    *audit(),
    sa.CheckConstraint("status IN ('held', 'returned', 'disposed')", name=op.f('ck_lost_items_status')),
    sa.CheckConstraint(CATEGORY, name=op.f('ck_lost_items_category')),
    sa.CheckConstraint("btrim(description) <> ''", name=op.f('ck_lost_items_description')),
    sa.CheckConstraint("num_nonnulls(room_id, place) >= 1", name=op.f('ck_lost_items_where')),
    sa.CheckConstraint("return_approved_by IS NULL OR (return_requested_by IS NOT NULL "
                       "AND return_approved_by <> return_requested_by)", name=op.f('ck_lost_items_two_people')),
    sa.CheckConstraint("status <> 'returned' OR (id_checked AND return_approved_by IS NOT NULL AND returned_at IS NOT NULL)",
                       name=op.f('ck_lost_items_returned')),
    sa.CheckConstraint("status <> 'disposed' OR (disposed_by IS NOT NULL AND disposed_at IS NOT NULL "
                       "AND disposed_at >= hold_until)", name=op.f('ck_lost_items_disposed')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_lost_items_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_lost_items_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_lost_items')),
    sa.UniqueConstraint('hotel_id', 'id', name=op.f('uq_lost_items_hotel_id_id')),  # target for same-hotel foreign keys
    )
    wall('lost_items', "status, storage_place, guest_ref, return_requested_by, return_requested_at, id_checked, "
                       "return_approved_by, return_approved_at, returned_at, disposed_by, disposed_at")
    op.create_table('loss_reports',
    sa.Column('description', sa.String(), nullable=False),
    sa.Column('category', sa.String(), nullable=False),
    sa.Column('room_id', sa.Uuid(), nullable=True),
    sa.Column('lost_on', sa.Date(), nullable=True),
    sa.Column('guest_ref', sa.String(), nullable=True),  # PMS reservation reference only, no name or phone
    sa.Column('status', sa.String(), server_default='open', nullable=False),
    sa.Column('lost_item_id', sa.Uuid(), nullable=True),
    *audit(),
    sa.CheckConstraint("status IN ('open', 'matched', 'closed')", name=op.f('ck_loss_reports_status')),
    sa.CheckConstraint(CATEGORY, name=op.f('ck_loss_reports_category')),
    sa.CheckConstraint("btrim(description) <> ''", name=op.f('ck_loss_reports_description')),
    sa.CheckConstraint("status <> 'matched' OR lost_item_id IS NOT NULL", name=op.f('ck_loss_reports_matched')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_loss_reports_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'lost_item_id'], ['lost_items.hotel_id', 'lost_items.id'],
                            name=op.f('fk_loss_reports_hotel_id_lost_item_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_loss_reports_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_loss_reports')),
    )
    wall('loss_reports', "status, lost_item_id")
    op.alter_column('photos', 'task_id', nullable=True)
    op.add_column('photos', sa.Column('lost_item_id', sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f('fk_photos_hotel_id_lost_item_id'), 'photos', 'lost_items',
                          ['hotel_id', 'lost_item_id'], ['hotel_id', 'id'])
    op.drop_constraint(op.f('ck_photos_slot'), 'photos', type_='check')
    op.create_check_constraint(op.f('ck_photos_slot'), 'photos', OLD_SLOT[:-1] + ", 'item')")
    # A task photo or an item photo, never both; item photos use slot 'item' and only they do.
    op.create_check_constraint(op.f('ck_photos_one_owner'), 'photos',
                               "num_nonnulls(task_id, lost_item_id) = 1 AND (lost_item_id IS NULL) = (slot <> 'item')")


def downgrade() -> None:
    op.execute("DELETE FROM photos WHERE lost_item_id IS NOT NULL")  # DELETES ALL ITEM PHOTO ROWS (the files stay on disk)
    op.drop_constraint(op.f('ck_photos_one_owner'), 'photos', type_='check')
    op.drop_constraint(op.f('ck_photos_slot'), 'photos', type_='check')
    op.create_check_constraint(op.f('ck_photos_slot'), 'photos', OLD_SLOT)
    op.drop_constraint(op.f('fk_photos_hotel_id_lost_item_id'), 'photos', type_='foreignkey')
    op.drop_column('photos', 'lost_item_id')
    op.alter_column('photos', 'task_id', nullable=False)
    op.drop_table('loss_reports')  # DELETES ALL LOSS REPORTS
    op.drop_table('lost_items')  # DELETES ALL LOST ITEMS
