"""photos, ai_calls and next_job(kinds): the AI photo check.

photos: one row per uploaded photo (the file sits on disk, named by the row id). Add-only.
ai_calls: one add-only row per AI call (model, fake/live, tokens, cost, time). No prompt, no answer text.
next_job(kinds): the worker can run slow photo checks in their own loop, so routing never waits for the AI.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0015'
down_revision: Union[str, Sequence[str], None] = '0014'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def audit() -> list:
    return [
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    ]
OLD_NEXT_JOB = """CREATE FUNCTION next_job() RETURNS TABLE (id uuid, hotel_id uuid)
    LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
    AS $$ SELECT j.id, j.hotel_id FROM jobs j WHERE j.status = 'pending'
          ORDER BY j.created_at, j.id LIMIT 1 FOR UPDATE SKIP LOCKED $$"""


def wall(table: str) -> None:
    op.create_index(op.f(f'ix_{table}_hotel_id'), table, ['hotel_id'], unique=False)
    op.execute(f"GRANT SELECT, INSERT ON {table} TO hk_app")  # add-only
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON {table} USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def upgrade() -> None:
    op.create_unique_constraint(op.f('uq_tasks_hotel_id_id'), 'tasks', ['hotel_id', 'id'])  # target for photos
    op.create_table('photos',
    sa.Column('task_id', sa.Uuid(), nullable=False),
    sa.Column('slot', sa.String(), nullable=False),
    sa.Column('sha256', sa.String(), nullable=False),
    *audit(),
    sa.CheckConstraint("slot IN ('bed', 'bathroom', 'mirror', 'floor', 'overview')", name=op.f('ck_photos_slot')),
    sa.ForeignKeyConstraint(['hotel_id', 'task_id'], ['tasks.hotel_id', 'tasks.id'], name=op.f('fk_photos_hotel_id_task_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_photos_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_photos')),
    )
    wall('photos')
    op.create_table('ai_calls',
    sa.Column('agent', sa.String(), nullable=False),
    sa.Column('model', sa.String(), nullable=False),
    sa.Column('mode', sa.String(), nullable=False),
    sa.Column('status', sa.String(), nullable=False),
    sa.Column('tokens_in', sa.Integer(), nullable=True),
    sa.Column('tokens_out', sa.Integer(), nullable=True),
    sa.Column('cost_usd', sa.Numeric(10, 6), nullable=True),
    sa.Column('ms', sa.Integer(), nullable=False),
    sa.Column('error', sa.String(), nullable=True),
    *audit(),
    sa.CheckConstraint("mode IN ('fake', 'live')", name=op.f('ck_ai_calls_mode')),
    sa.CheckConstraint("status IN ('ok', 'error')", name=op.f('ck_ai_calls_status')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_ai_calls_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_calls')),
    )
    wall('ai_calls')
    op.execute("DROP FUNCTION next_job()")
    op.execute("""CREATE FUNCTION next_job(kinds text[] DEFAULT NULL) RETURNS TABLE (id uuid, hotel_id uuid)
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
        AS $$ SELECT j.id, j.hotel_id FROM jobs j WHERE j.status = 'pending' AND (kinds IS NULL OR j.kind = ANY(kinds))
              ORDER BY j.created_at, j.id LIMIT 1 FOR UPDATE SKIP LOCKED $$""")
    op.execute("REVOKE ALL ON FUNCTION next_job(text[]) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION next_job(text[]) TO hk_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION next_job(text[])")
    op.execute(OLD_NEXT_JOB)
    op.execute("REVOKE ALL ON FUNCTION next_job() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION next_job() TO hk_app")
    op.drop_table('ai_calls')  # DELETES ALL AI CALL LOGS
    op.drop_table('photos')  # DELETES ALL PHOTO ROWS (the files stay on disk)
    op.drop_constraint(op.f('uq_tasks_hotel_id_id'), 'tasks', type_='unique')
