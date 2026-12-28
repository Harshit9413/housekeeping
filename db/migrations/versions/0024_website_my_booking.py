"""Website bookings: price, extras, last day to cancel, and a private code so the guest can see and cancel the booking.

Only a hash of the code is saved. The price and the last day are saved with the booking, so later changes never touch it.

Going back loses the prices, extras, cancel days and private links. Cancelled bookings lose their rooms first,
or they would hold them again.

Revision ID: 0024
Revises: 0023
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0024"
down_revision: Union[str, Sequence[str], None] = "0023"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLS = (("extras", postgresql.ARRAY(sa.Text())), ("total", sa.Integer()), ("currency", sa.Text()), ("cancel_until", sa.Date()),
        ("token_hash", sa.Text()), ("cancelled_at", sa.DateTime(timezone=True)))  # fmt: skip
CHECKS = {
    "extras": "extras <@ ARRAY['pickup', 'early_checkin']",
    "total": "total >= 0 AND (total IS NULL) = (currency IS NULL) AND (total IS NULL OR room_ids IS NOT NULL)",
    "my_booking": "kind = 'room' OR num_nonnulls(extras, total, currency, cancel_until, token_hash, cancelled_at) = 0",
}


def upgrade() -> None:
    for name, kind in COLS:
        op.add_column("website_requests", sa.Column(name, kind, nullable=True))
    for name, rule in CHECKS.items():
        op.create_check_constraint(op.f(f"ck_website_requests_{name}"), "website_requests", rule)
    op.create_index("uq_website_requests_token_hash", "website_requests", ["token_hash"], unique=True)
    op.execute("GRANT UPDATE (cancelled_at) ON website_requests TO hk_app")


def downgrade() -> None:
    op.execute("UPDATE website_requests SET total = NULL, currency = NULL, room_ids = NULL WHERE cancelled_at IS NOT NULL")
    op.drop_index("uq_website_requests_token_hash", "website_requests")
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_website_requests_{name}"), "website_requests")
    for name, _ in COLS:
        op.drop_column("website_requests", name)
