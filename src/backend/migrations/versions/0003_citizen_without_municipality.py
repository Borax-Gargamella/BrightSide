"""Drop the municipality of the citizen: a citizen can own properties in several municipalities.

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    """Drop `citizen.municipality_id` and its foreign key (issue #13)."""
    with op.batch_alter_table("citizen") as batch:
        batch.drop_column("municipality_id")


def downgrade():
    """Add `citizen.municipality_id` back, nullable: the old values are lost."""
    with op.batch_alter_table("citizen") as batch:
        batch.add_column(sa.Column("municipality_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "citizen_municipality_id_fkey", "municipality", ["municipality_id"], ["id"]
        )
