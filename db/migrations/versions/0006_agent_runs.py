"""agent_runs (P2-T07): one add-only log row per finished agent run, with the hotel wall

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def upgrade() -> None:
    # Target for the same-hotel link below: a run can only point at an event of its own hotel.
    op.create_unique_constraint(op.f('uq_events_outbox_hotel_id_id'), 'events_outbox', ['hotel_id', 'id'])
    op.create_table('agent_runs',
    sa.Column('agent_name', sa.String(), nullable=False),
    sa.Column('input_event_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(), nullable=False),
    sa.Column('output', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('error_reason', sa.String(), nullable=True),
    sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("agent_name <> ''", name=op.f('ck_agent_runs_not_empty')),
    sa.CheckConstraint("status IN ('ok', 'needs_review', 'error')", name=op.f('ck_agent_runs_status')),
    sa.ForeignKeyConstraint(['hotel_id', 'input_event_id'], ['events_outbox.hotel_id', 'events_outbox.id'], name=op.f('fk_agent_runs_hotel_id_input_event_id')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_agent_runs_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_agent_runs')),
    sa.UniqueConstraint('hotel_id', 'agent_name', 'input_event_id', name=op.f('uq_agent_runs_hotel_id_agent_name_input_event_id'))
    )
    op.create_index(op.f('ix_agent_runs_hotel_id'), 'agent_runs', ['hotel_id'], unique=False)
    # Hotel wall, as in 0002/0004/0005. Add-only (DATA_MODEL §1 rule 3): the app may read and add runs, never change or delete one.
    op.execute("GRANT SELECT, INSERT ON agent_runs TO hk_app")
    op.execute("ALTER TABLE agent_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE agent_runs FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON agent_runs USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def downgrade() -> None:
    op.drop_table('agent_runs')  # DELETES ALL RUN LOGS; also drops its policy and grants
    op.drop_constraint(op.f('uq_events_outbox_hotel_id_id'), 'events_outbox', type_='unique')
