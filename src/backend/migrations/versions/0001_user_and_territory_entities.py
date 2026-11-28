"""User and territory entities: credentials, region, municipality, installer, citizen.

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

ROLE = sa.Enum("CITIZEN", "MUNICIPALITY", "INSTALLER", "REGION", "ADMIN", name="role")
ISEE_BAND = sa.Enum("LOW", "LOWER_MIDDLE", "UPPER_MIDDLE", "HIGH", name="isee_band")


def upgrade():
    """Create the five tables of issue #5, part 1."""
    op.create_table(
        "credentials",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", ROLE, nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "region",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("credentials_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["credentials_id"], ["credentials.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("credentials_id"),
    )
    op.create_table(
        "installer",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("vat_number", sa.String(length=32), nullable=False),
        sa.Column("certified_email", sa.String(length=255), nullable=False),
        sa.Column("contact_person", sa.String(length=255), nullable=False),
        sa.Column("operating_area", sa.String(length=255), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("credentials_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["credentials_id"], ["credentials.id"]),
        sa.ForeignKeyConstraint(["region_id"], ["region.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("credentials_id"),
        sa.UniqueConstraint("vat_number"),
    )
    op.create_table(
        "municipality",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("province", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("credentials_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["credentials_id"], ["credentials.id"]),
        sa.ForeignKeyConstraint(["region_id"], ["region.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("credentials_id"),
    )
    op.create_table(
        "citizen",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("first_name", sa.String(length=255), nullable=False),
        sa.Column("last_name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("isee_band", ISEE_BAND, nullable=True),
        sa.Column("municipality_id", sa.Integer(), nullable=False),
        sa.Column("credentials_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["credentials_id"], ["credentials.id"]),
        sa.ForeignKeyConstraint(["municipality_id"], ["municipality.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("credentials_id"),
        sa.UniqueConstraint("email"),
    )


def downgrade():
    """Drop the tables and, on PostgreSQL, their enum types."""
    op.drop_table("citizen")
    op.drop_table("municipality")
    op.drop_table("installer")
    op.drop_table("region")
    op.drop_table("credentials")
    bind = op.get_bind()
    ISEE_BAND.drop(bind, checkfirst=True)
    ROLE.drop(bind, checkfirst=True)
