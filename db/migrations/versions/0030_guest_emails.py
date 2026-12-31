"""Guest emails: booking number, the prices of one night and of each extra, and the email result of a message.

booking_no: 1001, 1002... in each hotel, for new bookings only. rates: {"deluxe": 12000, "pickup": 1500}, as they were when booked.
Bookings from before keep both empty. mail: 'guest_only' and 'hotel_only' are for messages, where two emails go out.

Revision ID: 0030
Revises: 0029
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0030"
down_revision: Union[str, Sequence[str], None] = "0029"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

T = "website_requests"
MAIL, BOOKING, NUMBER = (op.f(f"ck_{T}_{n}") for n in ("mail", "booking", "number"))


def upgrade() -> None:
    op.add_column(T, sa.Column("booking_no", sa.Integer(), nullable=True))
    op.add_column(T, sa.Column("rates", postgresql.JSONB(), nullable=True))
    op.create_index("uq_website_requests_booking_no", T, ["hotel_id", "booking_no"], unique=True)
    op.create_check_constraint(NUMBER, T, "kind = 'room' OR num_nonnulls(booking_no, rates) = 0")
    op.drop_constraint(MAIL, T)
    op.create_check_constraint(MAIL, T, "mail IN ('sent', 'failed') OR (kind = 'message' AND mail IN ('guest_only', 'hotel_only'))")
    op.drop_constraint(BOOKING, T)
    op.create_check_constraint(BOOKING, T, "kind = 'room' OR room_ids IS NULL")


def downgrade() -> None:
    op.execute(f"UPDATE {T} SET mail = NULL WHERE kind = 'message'")
    op.drop_constraint(BOOKING, T)
    op.create_check_constraint(BOOKING, T, "kind = 'room' OR (room_ids IS NULL AND mail IS NULL)")
    op.drop_constraint(MAIL, T)
    op.create_check_constraint(MAIL, T, "mail IN ('sent', 'failed')")
    op.drop_constraint(NUMBER, T)
    op.drop_index("uq_website_requests_booking_no", T)
    op.drop_column(T, "rates")
    op.drop_column(T, "booking_no")
