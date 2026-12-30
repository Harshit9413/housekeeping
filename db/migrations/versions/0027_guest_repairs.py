"""Repairs: is it a report of the guest who is in the room now?

guest_now: true for a guest's own report, until that guest checks out (worker/orchestrator.py). The guest page lists
only these, so a guest never sees what the guest before them wrote.
The "open only once" rule was one for everybody, so an open report of an earlier guest, or of the staff, stopped a new
guest from reporting. Now staff reports (no details) and the report of the guest in the room each have their own.
Going back CLOSES all but the newest open report of the same thing in a room: the old rule allows only one.

Revision ID: 0027
Revises: 0026
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: Union[str, Sequence[str], None] = "0026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLS = ["hotel_id", "room_id", "item", "blocks_room"]


def upgrade() -> None:
    op.add_column("repairs", sa.Column("guest_now", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    # Reports of the guests who are in their rooms now: not from before the room's last checkout.
    op.execute("SET LOCAL row_security = off")  # as 0020: fail loudly instead of changing nothing
    op.execute("""
        UPDATE repairs p SET guest_now = true FROM rooms r
        WHERE r.hotel_id = p.hotel_id AND r.id = p.room_id AND r.occupancy IN ('occupied', 'due_out')
          AND (p.created_by = 'guest' OR p.details IS NOT NULL) AND p.checked_at IS NULL
          AND NOT EXISTS (SELECT 1 FROM events_outbox e WHERE e.hotel_id = p.hotel_id AND e.event_name = 'pms.checkout'
                          AND e.payload->>'room_id' = p.room_id::text AND e.created_at >= p.created_at)""")
    op.execute("SET LOCAL row_security = on")
    op.drop_index("uq_repairs_one_open", "repairs")
    op.create_index("uq_repairs_one_open", "repairs", COLS, unique=True,
                    postgresql_where=sa.text("fixed_at IS NULL AND details IS NULL AND NOT guest_now"))
    op.create_index("uq_repairs_one_open_guest", "repairs", ["hotel_id", "room_id"], unique=True,
                    postgresql_where=sa.text("fixed_at IS NULL AND guest_now"))
    op.execute("GRANT UPDATE (guest_now) ON repairs TO hk_app")


def downgrade() -> None:
    op.execute("SET LOCAL row_security = off")
    op.execute("""
        UPDATE repairs p SET fixed_at = now(), checked_at = now(), outcome = 'closed', updated_at = now(), updated_by = 'migration 0027'
        WHERE p.fixed_at IS NULL AND EXISTS (SELECT 1 FROM repairs n WHERE n.hotel_id = p.hotel_id AND n.room_id = p.room_id
          AND n.item = p.item AND n.blocks_room = p.blocks_room AND n.fixed_at IS NULL AND (n.created_at, n.id) > (p.created_at, p.id))""")
    op.execute("SET LOCAL row_security = on")
    op.drop_index("uq_repairs_one_open_guest", "repairs")
    op.drop_index("uq_repairs_one_open", "repairs")
    op.create_index("uq_repairs_one_open", "repairs", COLS, unique=True, postgresql_where=sa.text("fixed_at IS NULL"))
    op.drop_column("repairs", "guest_now")
