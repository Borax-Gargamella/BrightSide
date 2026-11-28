"""Domain and assistant entities, the association tables and the pgvector extension.

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-28
"""

import sqlalchemy as sa
from alembic import op

from models.types import VectorEmbedding

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

ENUM_NAMES = (
    "enrollment_status",
    "offer_status",
    "lot_status",
    "campaign_status",
    "question_category",
)


def upgrade():
    """Create the tables of issue #5, part 2, and the pgvector extension on PostgreSQL."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "conversation",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("screen", sa.String(length=255), nullable=False),
        sa.Column("source_field", sa.String(length=255), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "knowledge_base_content",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", VectorEmbedding(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "office_contact",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("office", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "package",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_table(
        "static_faq",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "question",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("text", sa.String(length=1000), nullable=False),
        sa.Column("validation_result", sa.String(length=255), nullable=True),
        sa.Column(
            "category",
            sa.Enum("IN_SCOPE", "OUT_OF_SCOPE", "PERSONAL_ESTIMATE", name="question_category"),
            nullable=True,
        ),
        sa.Column("conversation_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"],
            ["conversation.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "answer",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("cited_sources", sa.Text(), nullable=True),
        sa.Column("suggested_section", sa.String(length=255), nullable=True),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["question.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id"),
    )
    op.create_table(
        "answer_content",
        sa.Column("answer_id", sa.Integer(), nullable=False),
        sa.Column("content_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["answer_id"],
            ["answer.id"],
        ),
        sa.ForeignKeyConstraint(
            ["content_id"],
            ["knowledge_base_content.id"],
        ),
        sa.PrimaryKeyConstraint("answer_id", "content_id"),
    )
    op.create_table(
        "campaign",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("opening_date", sa.Date(), nullable=False),
        sa.Column("closing_date", sa.Date(), nullable=False),
        sa.Column("min_enrollments", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("SCHEDULED", "OPEN", "CANCELLED", "CLOSED", name="campaign_status"),
            nullable=False,
        ),
        sa.Column("municipality_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["municipality_id"],
            ["municipality.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "campaign_package",
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("package_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
        ),
        sa.ForeignKeyConstraint(
            ["package_id"],
            ["package.id"],
        ),
        sa.PrimaryKeyConstraint("campaign_id", "package_id"),
    )
    op.create_table(
        "lot",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("member_count", sa.Integer(), nullable=False),
        sa.Column("total_power_kwp", sa.Float(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("status", sa.Enum("OPEN", "CLOSED", name="lot_status"), nullable=False),
        sa.Column("offers_closing_date", sa.Date(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "property",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("roof_type", sa.String(length=64), nullable=True),
        sa.Column("roof_orientation", sa.String(length=64), nullable=True),
        sa.Column("available_area", sa.Float(), nullable=True),
        sa.Column("contracted_power", sa.Float(), nullable=True),
        sa.Column("annual_consumption", sa.Float(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("citizen_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["citizen_id"],
            ["citizen.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "energy_sheet",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("generation_date", sa.Date(), nullable=False),
        sa.Column("system_size", sa.Float(), nullable=False),
        sa.Column("battery_benefit", sa.Text(), nullable=True),
        sa.Column("incentives", sa.Text(), nullable=True),
        sa.Column("rec_zone", sa.String(length=255), nullable=True),
        sa.Column("property_id", sa.Integer(), nullable=False),
        sa.Column("citizen_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["citizen_id"],
            ["citizen.id"],
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["property.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "lot_package",
        sa.Column("lot_id", sa.Integer(), nullable=False),
        sa.Column("package_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["lot_id"],
            ["lot.id"],
        ),
        sa.ForeignKeyConstraint(
            ["package_id"],
            ["package.id"],
        ),
        sa.PrimaryKeyConstraint("lot_id", "package_id"),
    )
    op.create_table(
        "offer",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("price_per_kwp", sa.Float(), nullable=False),
        sa.Column("warranty_years", sa.Integer(), nullable=False),
        sa.Column("installation_days", sa.Integer(), nullable=False),
        sa.Column("status", sa.Enum("SUBMITTED", "WITHDRAWN", name="offer_status"), nullable=False),
        sa.Column("lot_id", sa.Integer(), nullable=False),
        sa.Column("installer_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["installer_id"],
            ["installer.id"],
        ),
        sa.ForeignKeyConstraint(
            ["lot_id"],
            ["lot.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lot_id", "installer_id"),
    )
    op.create_table(
        "enrollment",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("enrollment_date", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.Enum("ACTIVE", "WITHDRAWN", name="enrollment_status"), nullable=False
        ),
        sa.Column("citizen_id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("package_id", sa.Integer(), nullable=False),
        sa.Column("energy_sheet_id", sa.Integer(), nullable=True),
        sa.Column("lot_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["campaign_id"],
            ["campaign.id"],
        ),
        sa.ForeignKeyConstraint(
            ["citizen_id"],
            ["citizen.id"],
        ),
        sa.ForeignKeyConstraint(
            ["energy_sheet_id"],
            ["energy_sheet.id"],
        ),
        sa.ForeignKeyConstraint(
            ["lot_id"],
            ["lot.id"],
        ),
        sa.ForeignKeyConstraint(
            ["package_id"],
            ["package.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade():
    """Drop the tables and, on PostgreSQL, their enum types. The extension is kept."""
    op.drop_table("enrollment")
    op.drop_table("offer")
    op.drop_table("lot_package")
    op.drop_table("energy_sheet")
    op.drop_table("property")
    op.drop_table("lot")
    op.drop_table("campaign_package")
    op.drop_table("campaign")
    op.drop_table("answer_content")
    op.drop_table("answer")
    op.drop_table("question")
    op.drop_table("static_faq")
    op.drop_table("package")
    op.drop_table("office_contact")
    op.drop_table("knowledge_base_content")
    op.drop_table("conversation")
    bind = op.get_bind()
    for enum_name in ENUM_NAMES:
        sa.Enum(name=enum_name).drop(bind, checkfirst=True)
