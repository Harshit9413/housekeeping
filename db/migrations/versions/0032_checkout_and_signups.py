"""Bookings: when did the guest check out? Sign-ups: no role before an admin approves. Guests: several different open reports.

checked_out_at: set in the same step as the checkout of the booking's last room.
users.role_id may be empty, but never for a user who is on. Sign-ups from before keep the "front desk" that only filled the column.
A guest in the room may have several open reports, but not the same words twice.
No row is changed. Going back fills the empty roles with front_desk (those users are off), and an open guest report that is not the
newest of its room is no longer shown on the guest's page (the staff still have it).

Revision ID: 0032
Revises: 0031
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0032"
down_revision: Union[str, Sequence[str], None] = "0031"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OPEN = sa.text("fixed_at IS NULL AND guest_now")


def upgrade() -> None:
    op.add_column("website_requests", sa.Column("checked_out_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(op.f("ck_website_requests_checked_out"), "website_requests", "checked_out_at IS NULL OR checked_in_at IS NOT NULL")
    op.execute("GRANT UPDATE (checked_out_at) ON website_requests TO hk_app")
    op.alter_column("users", "role_id", nullable=True)
    op.create_check_constraint(op.f("ck_users_role_when_on"), "users", "role_id IS NOT NULL OR NOT is_active")
    op.drop_index("uq_repairs_one_open_guest", "repairs")
    op.create_index("uq_repairs_one_open_guest", "repairs", ["hotel_id", "room_id", sa.text("lower(details)")], unique=True, postgresql_where=OPEN)


def downgrade() -> None:
    op.execute("SET LOCAL row_security = off")  # as 0020: fail loudly instead of changing nothing
    op.execute("""
        UPDATE repairs p SET guest_now = false WHERE p.fixed_at IS NULL AND p.guest_now AND EXISTS (SELECT 1 FROM repairs n
          WHERE n.hotel_id = p.hotel_id AND n.room_id = p.room_id AND n.fixed_at IS NULL AND n.guest_now AND n.id > p.id)""")
    op.execute("UPDATE users u SET role_id = r.id FROM roles r WHERE u.role_id IS NULL AND r.hotel_id = u.hotel_id AND r.name = 'front_desk'")
    op.execute("SET LOCAL row_security = on")
    op.drop_index("uq_repairs_one_open_guest", "repairs")
    op.create_index("uq_repairs_one_open_guest", "repairs", ["hotel_id", "room_id"], unique=True, postgresql_where=OPEN)
    op.drop_constraint(op.f("ck_users_role_when_on"), "users")
    op.alter_column("users", "role_id", nullable=False)
    op.drop_constraint(op.f("ck_website_requests_checked_out"), "website_requests")
    op.drop_column("website_requests", "checked_out_at")
