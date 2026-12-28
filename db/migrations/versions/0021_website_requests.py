"""Website requests: a room request or a contact message from the public hotel website, for the front desk.

It is a request, not a confirmed booking. Only a name and an email are kept, so the front desk can answer.

Revision ID: 0021
Revises: 0020
Create Date: 2026-12-23

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '0021'
down_revision: Union[str, Sequence[str], None] = '0020'
branch_labels = None
depends_on = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002


def upgrade() -> None:
    op.create_table('website_requests',
    sa.Column('kind', sa.String(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('email', sa.String(length=120), nullable=False),
    sa.Column('message', sa.String(length=1000), nullable=True),
    sa.Column('room_type', sa.String(), nullable=True),  # NULL = any room
    sa.Column('arrive', sa.Date(), nullable=True),
    sa.Column('leave', sa.Date(), nullable=True),
    sa.Column('rooms', sa.Integer(), nullable=True),
    sa.Column('adults', sa.Integer(), nullable=True),
    sa.Column('children', sa.Integer(), nullable=True),
    sa.Column('status', sa.String(), server_default='open', nullable=False),
    sa.Column('done_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint("kind IN ('room', 'message')", name=op.f('ck_website_requests_kind')),
    sa.CheckConstraint("room_type IN ('standard', 'regular', 'deluxe')", name=op.f('ck_website_requests_room_type')),
    sa.CheckConstraint("status IN ('open', 'done')", name=op.f('ck_website_requests_status')),
    sa.CheckConstraint("(status = 'done') = (done_at IS NOT NULL)", name=op.f('ck_website_requests_done')),
    sa.CheckConstraint("CASE kind WHEN 'room' THEN message IS NULL AND num_nonnulls(arrive, leave, rooms, adults, children) = 5 "
                       "ELSE message IS NOT NULL AND num_nonnulls(room_type, arrive, leave, rooms, adults, children) = 0 END",
                       name=op.f('ck_website_requests_fields')),
    sa.CheckConstraint("leave > arrive", name=op.f('ck_website_requests_dates')),
    sa.CheckConstraint("rooms BETWEEN 1 AND 9 AND adults BETWEEN 1 AND 9 AND children BETWEEN 0 AND 9",
                       name=op.f('ck_website_requests_counts')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_website_requests_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_website_requests')),
    )
    op.create_index('ix_website_requests_hotel_id_status', 'website_requests', ['hotel_id', 'status'])
    op.create_index(op.f('ix_website_requests_hotel_id'), 'website_requests', ['hotel_id'], unique=False)

    op.execute("GRANT SELECT, INSERT, UPDATE (status, done_at, updated_at, updated_by) ON website_requests TO hk_app")
    op.execute("ALTER TABLE website_requests ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE website_requests FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON website_requests USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")

    # The website has no login, so the API must find its hotel before the wall is set (same as hotel_of_email, 0002).
    # ponytail: one website = the first hotel. Give each hotel its own web address when a second one gets a site.
    op.execute("CREATE FUNCTION hotel_of_website() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER "
               "SET search_path = pg_catalog, public, pg_temp AS "
               "$$ SELECT id FROM hotels ORDER BY created_at, id LIMIT 1 $$")
    op.execute("REVOKE ALL ON FUNCTION hotel_of_website() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION hotel_of_website() TO hk_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION hotel_of_website()")
    op.drop_table('website_requests')
