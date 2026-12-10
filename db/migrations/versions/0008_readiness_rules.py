"""readiness rules (P2-T09): add-only, versioned rule sets per hotel; the newest version is active

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0008'
down_revision: Union[str, Sequence[str], None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CURRENT = "nullif(current_setting('app.hotel_id', true), '')::uuid"  # same as 0002
# Same text as RULES_SQL in db/models.py: R1, R4, R5, R6 always true; R2, R3 true or false; no other keys.
RULES_SQL = ("jsonb_typeof(rules) = 'object'"
             " AND rules @> '{\"R1\": true, \"R4\": true, \"R5\": true, \"R6\": true}'"
             " AND rules ?& ARRAY['R2','R3'] AND jsonb_typeof(rules->'R2') = 'boolean' AND jsonb_typeof(rules->'R3') = 'boolean'"
             " AND rules - ARRAY['R1','R2','R3','R4','R5','R6'] = '{}'::jsonb")


def upgrade() -> None:
    op.create_table('readiness_rule_sets',
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('rules', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('hotel_id', sa.Uuid(), nullable=False),
    sa.Column('id', sa.Uuid(), server_default=sa.text('uuidv7()'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by', sa.String(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_by', sa.String(), nullable=False),
    sa.CheckConstraint('version >= 1', name=op.f('ck_readiness_rule_sets_version')),
    sa.CheckConstraint(RULES_SQL, name=op.f('ck_readiness_rule_sets_rules')),
    sa.ForeignKeyConstraint(['hotel_id'], ['hotels.id'], name=op.f('fk_readiness_rule_sets_hotel_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_readiness_rule_sets')),
    sa.UniqueConstraint('hotel_id', 'version', name=op.f('uq_readiness_rule_sets_hotel_id_version'))
    )
    op.create_index(op.f('ix_readiness_rule_sets_hotel_id'), 'readiness_rule_sets', ['hotel_id'], unique=False)
    # Hotel wall, as in 0007. Add-only: a change is a new version row, never an edit (safety rule 4).
    op.execute("GRANT SELECT, INSERT ON readiness_rule_sets TO hk_app")
    op.execute("ALTER TABLE readiness_rule_sets ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE readiness_rule_sets FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY hotel_wall ON readiness_rule_sets USING (hotel_id = {CURRENT}) WITH CHECK (hotel_id = {CURRENT})")


def downgrade() -> None:
    op.drop_table('readiness_rule_sets')  # DELETES ALL RULE SETS; also drops its policy and grants
