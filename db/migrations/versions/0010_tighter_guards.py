"""tighter guards (P2-T10 fix): each room change must add 1 to version; one open task per room

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op

revision: str = '0010'
down_revision: Union[str, Sequence[str], None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Body of rooms_need_history(); {extra} adds a check before the history check.
FN = """
    CREATE OR REPLACE FUNCTION rooms_need_history() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF {extra}NOT EXISTS (SELECT 1 FROM room_status_history
                       WHERE room_id = NEW.id AND hotel_id = NEW.hotel_id AND created_at = now()) THEN
            RAISE EXCEPTION 'room % changed without a room_status_history row (or version not +1); use db.rooms.change_room', NEW.id;
        END IF;
        RETURN NULL;
    END $$"""


def upgrade() -> None:
    # ISS-028 gap: change_room adds 1 to version, so a plain UPDATE after it in the same step is now caught too.
    # ponytail: stops mistakes, not attacks: a plain UPDATE that also adds 1 to version is still let through.
    op.execute(FN.format(extra="NEW.version IS DISTINCT FROM OLD.version + 1 OR "))
    # ISS-032 (2): at most one task per room that is not ready yet.
    op.execute("CREATE UNIQUE INDEX uq_tasks_one_open_per_room ON tasks (hotel_id, room_id) WHERE status <> 'ready'")


def downgrade() -> None:
    op.execute("DROP INDEX uq_tasks_one_open_per_room")
    op.execute(FN.format(extra=""))
