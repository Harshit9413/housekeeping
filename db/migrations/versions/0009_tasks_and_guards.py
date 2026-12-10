"""tasks and two guards (P2-T10): only agent #4 sets a task to ready; every room change needs a history row

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def upgrade() -> None:
    op.create_table('tasks',
    sa.Column('room_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(), server_default='pending', nullable=False),
    sa.Column('priority', sa.Integer(), nullable=True),
    sa.Column('priority_reason', sa.String(), nullable=True),
    sa.Column('staff_id', sa.Uuid(), nullable=True),
    sa.Column('assign_reason', sa.String(), nullable=True),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("status IN ('pending', 'assigned', 'ready', 'not_ready')", name=op.f('ck_tasks_status')),
    sa.ForeignKeyConstraint(['hotel_id', 'room_id'], ['rooms.hotel_id', 'rooms.id'], name=op.f('fk_tasks_hotel_id_room_id')),
    sa.ForeignKeyConstraint(['hotel_id', 'staff_id'], ['staff.hotel_id', 'staff.id'], name=op.f('fk_tasks_hotel_id_staff_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_tasks_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_tasks'))
    )
    op.create_index(op.f('ix_tasks_hotel_id'), 'tasks', ['hotel_id'], unique=False)
    # Hotel wall, as in 0008.
    op.execute("GRANT SELECT, INSERT, UPDATE ON tasks TO hk_app")
    op.execute("ALTER TABLE tasks ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tasks FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON tasks USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")

    # Safety rule 3: only agent #4 sets ready. Agent #4 (P2-T13) runs set_config('app.agent', 'agent:#4', true).
    # ponytail: stops mistakes, not attacks: any code with the hk_app login could set app.agent itself.
    op.execute("""
        CREATE FUNCTION tasks_ready_only_by_agent_4() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.status = 'ready' AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM 'ready') AND current_setting('app.agent', true) IS DISTINCT FROM 'agent:#4' THEN
                RAISE EXCEPTION 'only agent #4 may set a task to ready';
            END IF;
            RETURN NEW;
        END $$""")
    op.execute("CREATE TRIGGER ready_only_by_agent_4 BEFORE INSERT OR UPDATE ON tasks "
               "FOR EACH ROW EXECUTE FUNCTION tasks_ready_only_by_agent_4()")

    # ISS-028: a room change must come with a room_status_history row (db.rooms.change_room writes both).
    # Checked when the step ends. now() = start of the step, so created_at = now() means "written in this step".
    # ponytail: a plain UPDATE after a change_room on the same room in the same step is not caught.
    op.execute("""
        CREATE FUNCTION rooms_need_history() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM room_status_history
                           WHERE room_id = NEW.id AND hotel_id = NEW.hotel_id AND created_at = now()) THEN
                RAISE EXCEPTION 'room % changed without a room_status_history row; use db.rooms.change_room', NEW.id;
            END IF;
            RETURN NULL;
        END $$""")
    op.execute("CREATE CONSTRAINT TRIGGER need_history AFTER UPDATE OF occupancy, condition, dnd, refused_service, make_up_room, late_checkout, early_arrival, vip ON rooms DEFERRABLE INITIALLY DEFERRED "
               "FOR EACH ROW EXECUTE FUNCTION rooms_need_history()")


def downgrade() -> None:
    op.execute("DROP TRIGGER need_history ON rooms")
    op.execute("DROP FUNCTION rooms_need_history()")
    op.drop_table('tasks')  # DELETES ALL TASKS; also drops its trigger, policy and grants
    op.execute("DROP FUNCTION tasks_ready_only_by_agent_4()")
