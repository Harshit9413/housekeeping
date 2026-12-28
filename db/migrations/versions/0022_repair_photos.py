"""Repair photos: the photo of a finished repair.

photos: a photo now belongs to a task, a lost item OR a repair (slot 'repair'), exactly one of them.
repairs: unique (hotel_id, id), the target for the same-hotel foreign key.
Downgrade deletes the repair photo rows (the old rules have no place for them).

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-24

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0022'
down_revision: Union[str, Sequence[str], None] = '0021'
branch_labels = None
depends_on = None

OLD_SLOT = "slot IN ('bed', 'bathroom', 'mirror', 'floor', 'overview', 'item')"
NEW_SLOT = "slot IN ('bed', 'bathroom', 'mirror', 'floor', 'overview', 'item', 'repair')"
OLD_OWNER = "num_nonnulls(task_id, lost_item_id) = 1 AND (lost_item_id IS NULL) = (slot <> 'item')"
NEW_OWNER = ("num_nonnulls(task_id, lost_item_id, repair_id) = 1 AND (lost_item_id IS NULL) = (slot <> 'item') "
             "AND (repair_id IS NULL) = (slot <> 'repair')")


def checks(slot: str, owner: str) -> None:
    for name, rule in (('ck_photos_slot', slot), ('ck_photos_one_owner', owner)):
        op.drop_constraint(op.f(name), 'photos', type_='check')
        op.create_check_constraint(op.f(name), 'photos', rule)


def upgrade() -> None:
    op.create_unique_constraint(op.f('uq_repairs_hotel_id_id'), 'repairs', ['hotel_id', 'id'])
    op.add_column('photos', sa.Column('repair_id', sa.Uuid(), nullable=True))
    op.create_foreign_key(op.f('fk_photos_hotel_id_repair_id'), 'photos', 'repairs', ['hotel_id', 'repair_id'], ['hotel_id', 'id'])
    checks(NEW_SLOT, NEW_OWNER)


def downgrade() -> None:
    op.execute("DELETE FROM photos WHERE repair_id IS NOT NULL")
    checks(OLD_SLOT, OLD_OWNER)
    op.drop_constraint(op.f('fk_photos_hotel_id_repair_id'), 'photos', type_='foreignkey')
    op.drop_column('photos', 'repair_id')
    op.drop_constraint(op.f('uq_repairs_hotel_id_id'), 'repairs', type_='unique')
