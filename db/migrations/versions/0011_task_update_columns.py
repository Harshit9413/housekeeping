"""app may update only the task columns the agents use (ISS-037 M-1): a Ready task can no longer move to another room

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op

revision: str = '0011'
down_revision: Union[str, Sequence[str], None] = '0010'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLS = "status, priority, priority_reason, staff_id, assign_reason, updated_at, updated_by"  # what agents #1, #2, #4 write


def upgrade() -> None:
    op.execute("REVOKE UPDATE ON tasks FROM hk_app")
    op.execute(f"GRANT UPDATE ({COLS}) ON tasks TO hk_app")


def downgrade() -> None:
    op.execute(f"REVOKE UPDATE ({COLS}) ON tasks FROM hk_app")
    op.execute("GRANT UPDATE ON tasks TO hk_app")
