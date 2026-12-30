"""Repairs: what the guest wrote about the broken thing (plain text). Empty for staff reports and for older reports.

Revision ID: 0026
Revises: 0025
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: Union[str, Sequence[str], None] = "0025"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("repairs", sa.Column("details", sa.Text(), nullable=True))
    op.create_check_constraint(op.f("ck_repairs_details"), "repairs", "char_length(details) BETWEEN 1 AND 300")


def downgrade() -> None:
    op.drop_constraint(op.f("ck_repairs_details"), "repairs")
    op.drop_column("repairs", "details")  # DELETES WHAT THE GUESTS WROTE
