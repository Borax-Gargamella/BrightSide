"""Add the municipality of the property: a citizen can own properties in several municipalities.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-02
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    """Add `property.municipality_id`, nullable: existing rows stay empty (PMs, 02/12/2026)."""
    with op.batch_alter_table("property") as batch:
        batch.add_column(sa.Column("municipality_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "property_municipality_id_fkey", "municipality", ["municipality_id"], ["id"]
        )


def downgrade():
    """Drop `property.municipality_id` and its foreign key: the values are lost."""
    with op.batch_alter_table("property") as batch:
        batch.drop_constraint("property_municipality_id_fkey", type_="foreignkey")
        batch.drop_column("municipality_id")
