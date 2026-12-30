"""Website bookings: when did the guest check in?

checked_in_at: the front desk pressed "Check in". Until then a room with a booking for today shows as "Arrival today".

Revision ID: 0028
Revises: 0027
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: Union[str, Sequence[str], None] = "0027"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("website_requests", sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(op.f("ck_website_requests_checked_in"), "website_requests",
                               "checked_in_at IS NULL OR (room_ids IS NOT NULL AND cancelled_at IS NULL)")
    op.execute("GRANT UPDATE (checked_in_at) ON website_requests TO hk_app")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_website_requests_checked_in"), "website_requests")
    op.drop_column("website_requests", "checked_in_at")
