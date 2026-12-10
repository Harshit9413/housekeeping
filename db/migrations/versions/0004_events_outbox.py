"""events_outbox (P2-T04): events saved in the same step as the change, with the hotel wall

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def upgrade() -> None:
    op.create_table('events_outbox',
    sa.Column('event_name', sa.String(), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    sa.Column('idempotency_key', sa.String(), nullable=False),
    sa.Column('status', sa.String(), server_default='pending', nullable=False),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("event_name <> '' AND idempotency_key <> ''", name=op.f('ck_events_outbox_not_empty')),
    sa.CheckConstraint("status IN ('pending', 'sent', 'failed')", name=op.f('ck_events_outbox_status')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_events_outbox_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_events_outbox')),
    sa.UniqueConstraint('hotel_id', 'idempotency_key', name=op.f('uq_events_outbox_hotel_id_idempotency_key'))
    )
    op.create_index(op.f('ix_events_outbox_hotel_id'), 'events_outbox', ['hotel_id'], unique=False)
    # Hotel wall, as in 0002. The app may read and add events, and change only the status
    # (and who/when changed it). No delete, no rewrite of an event.
    op.execute("GRANT SELECT, INSERT, UPDATE (status, updated_at, updated_by) ON events_outbox TO hk_app")
    op.execute("ALTER TABLE events_outbox ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE events_outbox FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON events_outbox USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def downgrade() -> None:
    op.drop_table('events_outbox')  # DELETES ALL EVENTS; also drops its policy and grants
