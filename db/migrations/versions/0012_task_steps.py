"""task steps (P3-T20): a task can also be 'cleaning' (cleaner pressed Start) and 'inspecting' (cleaner pressed Finish)

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op

revision: str = '0012'
down_revision: Union[str, Sequence[str], None] = '0011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD = "status IN ('pending', 'assigned', 'ready', 'not_ready')"
NEW = "status IN ('pending', 'assigned', 'cleaning', 'inspecting', 'ready', 'not_ready')"


def upgrade() -> None:
    op.drop_constraint(op.f("ck_tasks_status"), "tasks", type_="check")
    op.create_check_constraint(op.f("ck_tasks_status"), "tasks", NEW)


def downgrade() -> None:
    # Tasks in a new step go back to the step before it, so the old rule can be added again.
    op.execute("UPDATE tasks SET status = 'assigned' WHERE status = 'cleaning'")
    op.execute("UPDATE tasks SET status = 'not_ready' WHERE status = 'inspecting'")
    op.drop_constraint(op.f("ck_tasks_status"), "tasks", type_="check")
    op.create_check_constraint(op.f("ck_tasks_status"), "tasks", OLD)
