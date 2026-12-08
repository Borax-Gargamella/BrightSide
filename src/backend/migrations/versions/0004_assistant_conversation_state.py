"""The state of a conversation: the owner key, the warnings, the hourly limit.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-05
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# The columns `0004` puts on the two tables it touches, in the order of the models. On
# `conversation` they keep what must survive the cleaning of the conversation: `owner_key`
# is the HMAC of the user id, the id itself is never stored and the rows without a user keep
# it null; the warnings, the block and the hourly limit live here for the same reason. On
# `question` `asked_at` is the moment the question was asked, what the hourly limit counts.
NEW_COLUMNS = {
    "conversation": (
        "owner_key",
        "warnings",
        "blocked_until",
        "rate_window_start",
        "rate_count",
    ),
    "question": ("asked_at",),
}

# The one name the database must give the unique constraint: one conversation per user.
OWNER_KEY_CONSTRAINT = "uq_conversation_owner_key"


def upgrade():
    """Add the state of the conversation and the timestamp of the question."""
    with op.batch_alter_table("conversation") as batch_op:
        batch_op.add_column(sa.Column("owner_key", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("warnings", sa.Integer(), server_default="0", nullable=False))
        batch_op.add_column(sa.Column("blocked_until", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(
            sa.Column("rate_window_start", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("rate_count", sa.Integer(), server_default="0", nullable=False)
        )
        batch_op.create_unique_constraint(OWNER_KEY_CONSTRAINT, ["owner_key"])
    with op.batch_alter_table("question") as batch_op:
        batch_op.add_column(
            sa.Column(
                "asked_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
        )


def downgrade():
    """Give the timestamp of the question and the state of the conversation back."""
    with op.batch_alter_table("question") as batch_op:
        for name in reversed(NEW_COLUMNS["question"]):
            batch_op.drop_column(name)
    with op.batch_alter_table("conversation") as batch_op:
        batch_op.drop_constraint(OWNER_KEY_CONSTRAINT, type_="unique")
        for name in reversed(NEW_COLUMNS["conversation"]):
            batch_op.drop_column(name)
