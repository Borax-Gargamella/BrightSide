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
    """Add `citizen.municipality_id` back, nullable: the old values are lost.

    Revision 0001 created the column NOT NULL. The downgrade cannot restore that: the
    citizens registered after issue #13 have no municipality to put back, so after a
    downgrade to 0002 the column stays nullable and is empty for every citizen (PR #53
    review, documented in issue #14).
    """
    with op.batch_alter_table("citizen") as batch:
        batch.add_column(sa.Column("municipality_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "citizen_municipality_id_fkey", "municipality", ["municipality_id"], ["id"]
        )
