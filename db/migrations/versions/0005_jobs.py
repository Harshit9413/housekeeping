"""jobs (P2-T05): background work kept in Postgres, no queue library (D-023), with the hotel wall

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def upgrade() -> None:
    op.create_table('jobs',
    sa.Column('kind', sa.String(), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('status', sa.String(), server_default='pending', nullable=False),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("kind <> ''", name=op.f('ck_jobs_not_empty')),
    sa.CheckConstraint("status IN ('pending', 'done', 'failed')", name=op.f('ck_jobs_status')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_jobs_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_jobs'))
    )
    op.create_index(op.f('ix_jobs_hotel_id'), 'jobs', ['hotel_id'], unique=False)
    # Hotel wall, as in 0002 and 0004. The app may read and add jobs, and change only the status.
    op.execute("GRANT SELECT, INSERT (hotel_id, kind, payload, created_by, updated_by), "
        "UPDATE (status, updated_at, updated_by) ON jobs TO hk_app")
    op.execute("ALTER TABLE jobs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE jobs FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON jobs USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")
    # The worker does not know the hotel before it takes a job. This gives only the oldest
    # pending job's id and hotel, and locks that row until the worker's step ends.
    # SKIP LOCKED: two workers never take the same job.
    # ponytail: no index on status; add a partial index (WHERE status = 'pending') if the table grows big.
    op.execute("""CREATE FUNCTION next_job() RETURNS TABLE (id uuid, hotel_id uuid)
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
        AS $$ SELECT j.id, j.hotel_id FROM jobs j WHERE j.status = 'pending'
              ORDER BY j.created_at, j.id LIMIT 1 FOR UPDATE SKIP LOCKED $$""")
    op.execute("REVOKE ALL ON FUNCTION next_job() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION next_job() TO hk_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION next_job()")
    op.drop_table('jobs')  # DELETES ALL JOBS; also drops its policy and grants
