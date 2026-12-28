"""Website bookings: which rooms were assigned, and whether the email went out.

Revision ID: 0023
Revises: 0022
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0023"
down_revision: Union[str, Sequence[str], None] = "0022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("website_requests", sa.Column("room_ids", postgresql.ARRAY(sa.Uuid()), nullable=True))
    op.add_column("website_requests", sa.Column("mail", sa.Text(), nullable=True))
    op.create_check_constraint(op.f("ck_website_requests_mail"), "website_requests", "mail IN ('sent', 'failed')")
    op.create_check_constraint(
        op.f("ck_website_requests_booking"), "website_requests", "kind = 'room' OR (room_ids IS NULL AND mail IS NULL)"
    )
    op.execute("GRANT UPDATE (mail) ON website_requests TO hk_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (mail) ON website_requests FROM hk_app")
    op.drop_constraint(op.f("ck_website_requests_booking"), "website_requests")
    op.drop_constraint(op.f("ck_website_requests_mail"), "website_requests")
    op.drop_column("website_requests", "mail")
    op.drop_column("website_requests", "room_ids")
