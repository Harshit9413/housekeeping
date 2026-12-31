"""Website messages: what is it about?

topic: 'table' or 'spa', from the button the guest pressed. Empty for a normal message, a room request and everything saved before.

Revision ID: 0029
Revises: 0028
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: Union[str, Sequence[str], None] = "0028"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("website_requests", sa.Column("topic", sa.Text(), nullable=True))
    op.create_check_constraint(op.f("ck_website_requests_topic"), "website_requests",
                               "topic IS NULL OR (kind = 'message' AND topic IN ('table', 'spa'))")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_website_requests_topic"), "website_requests")
    op.drop_column("website_requests", "topic")
