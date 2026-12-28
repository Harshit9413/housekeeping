"""Website bookings: a second private code, for a guest who lost the first link and asks for a new one by email.

The first link keeps working. found_at = when the last one was asked for, so nobody can be flooded with emails.
Going back only stops the links that were sent this way.

Revision ID: 0025
Revises: 0024
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: Union[str, Sequence[str], None] = "0024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("website_requests", sa.Column("found_hash", sa.Text(), nullable=True))
    op.add_column("website_requests", sa.Column("found_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(op.f("ck_website_requests_found"), "website_requests", "kind = 'room' OR num_nonnulls(found_hash, found_at) = 0")
    op.create_index("uq_website_requests_found_hash", "website_requests", ["found_hash"], unique=True)
    op.execute("GRANT UPDATE (found_hash, found_at) ON website_requests TO hk_app")


def downgrade() -> None:
    op.drop_index("uq_website_requests_found_hash", "website_requests")
    op.drop_constraint(op.f("ck_website_requests_found"), "website_requests")
    op.drop_column("website_requests", "found_at")
    op.drop_column("website_requests", "found_hash")
