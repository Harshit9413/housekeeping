"""Rooms: turned off by the admin, and delete a room that was never used.

Every room starts as on. The app still has no DELETE right on rooms, tasks or the room history: it can only call
delete_unused_room, which checks the hotel and the history itself.

Revision ID: 0031
Revises: 0030
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: Union[str, Sequence[str], None] = "0030"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Anything that ever pointed at a room. The automatic first cleaning task that nobody started does not count, nor its own status line.
USED = "\n        OR ".join([
    "EXISTS (SELECT 1 FROM tasks t WHERE t.room_id = p_room AND (t.status NOT IN ('pending', 'assigned') "
    "OR EXISTS (SELECT 1 FROM photos f WHERE f.task_id = t.id)))",
    "EXISTS (SELECT 1 FROM room_status_history s WHERE s.room_id = p_room AND s.reason <> 'room_needs_cleaning event')",
    "EXISTS (SELECT 1 FROM website_requests w WHERE p_room = ANY(w.room_ids))",
    *(f"EXISTS (SELECT 1 FROM {t} x WHERE x.room_id = p_room)"
      for t in ("repairs", "lost_items", "loss_reports", "guest_requests", "minibar_uses", "laundry_movements")),
])


def upgrade() -> None:
    op.add_column("rooms", sa.Column("turned_off", sa.Boolean(), server_default=sa.text("false"), nullable=False))
    op.execute(f"""CREATE FUNCTION room_has_history(p_room uuid) RETURNS boolean LANGUAGE sql STABLE AS $$
        SELECT {USED} $$""")
    op.execute("""CREATE FUNCTION delete_unused_room(p_room uuid) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
        BEGIN
            PERFORM 1 FROM rooms WHERE id = p_room AND hotel_id = nullif(current_setting('app.hotel_id', true), '')::uuid FOR UPDATE;
            IF NOT FOUND OR room_has_history(p_room) THEN RETURN false; END IF;
            DELETE FROM tasks WHERE room_id = p_room;
            DELETE FROM room_status_history WHERE room_id = p_room;
            DELETE FROM rooms WHERE id = p_room;
            RETURN true;
        END $$""")
    op.execute("REVOKE EXECUTE ON FUNCTION delete_unused_room(uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION delete_unused_room(uuid) TO hk_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION delete_unused_room(uuid)")
    op.execute("DROP FUNCTION room_has_history(uuid)")
    op.drop_column("rooms", "turned_off")  # rooms that were off are on again
