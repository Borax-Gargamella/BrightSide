"""The knowledge base index: the node tree, the sections, the builds and the new columns.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-04
"""

import sqlalchemy as sa
from alembic import op

from models.types import FullTextVector, VectorEmbedding

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# The columns `0002` has not yet on `knowledge_base_content`, in the order of the model. The
# first two are the links to the tree, `index_profile` tells the structured chunks from the
# `b0` ones, the rest carry the chunk itself: its place, its text, its lexical channel.
NEW_COLUMNS = (
    "document_id",
    "section_id",
    "index_profile",
    "position",
    "embed_text",
    "token_count",
    "span_start",
    "span_end",
    "lex",
    "summary",
    "summary_embedding",
    "content_hash",
)

# The GIN index of the lexical channel lives on PostgreSQL only: SQLite, where the unit tests
# run, has no GIN. Exact search on about 1,300 rows, so no HNSW or IVFFlat index is needed.
LEX_INDEX = "ix_knowledge_base_content_lex"


def _is_postgresql() -> bool:
    """Tell whether the migration is running on PostgreSQL, the dialect of the current bind.

    Returns:
        True on PostgreSQL, False on any other database, SQLite first.
    """
    return op.get_bind().dialect.name == "postgresql"


def upgrade():
    """Create the tables of the index and add the new columns to the content table."""
    op.create_table(
        "kb_node",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("path", sa.String(length=255), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("description_origin", sa.String(length=16), nullable=False),
        sa.Column("description_embedding", VectorEmbedding(), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("file", sa.String(length=255), nullable=True),
        sa.CheckConstraint("kind IN ('root', 'set', 'document')", name="kb_node_kind"),
        sa.CheckConstraint(
            "description_origin IN ('manual', 'generated', 'approved')",
            name="kb_node_description_origin",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["kb_node.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("path"),
    )
    op.create_table(
        "kb_section",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("heading", sa.Text(), nullable=False),
        sa.Column("heading_path", sa.JSON(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("span_start", sa.Integer(), nullable=False),
        sa.Column("span_end", sa.Integer(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["kb_node.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["kb_section.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "position"),
    )
    op.create_index(
        "ix_kb_section_document_id",
        "kb_section",
        ["document_id"],
        unique=False,
    )
    op.create_table(
        "index_build",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("embedding_model", sa.String(length=255), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column("counts", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    # Batch mode: on SQLite a table is rebuilt, on PostgreSQL plain ALTERs are emitted.
    with op.batch_alter_table("knowledge_base_content") as batch_op:
        batch_op.add_column(sa.Column("document_id", sa.Uuid(), nullable=True))
        batch_op.add_column(sa.Column("section_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "index_profile",
                sa.String(length=16),
                server_default="structured",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("position", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("embed_text", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("token_count", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("span_start", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("span_end", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("lex", FullTextVector(), nullable=True))
        batch_op.add_column(sa.Column("summary", sa.Text(), nullable=True))
        batch_op.add_column(sa.Column("summary_embedding", VectorEmbedding(), nullable=True))
        batch_op.add_column(sa.Column("content_hash", sa.String(length=64), nullable=True))
        batch_op.create_index(
            "ix_knowledge_base_content_content_hash",
            ["content_hash"],
            unique=False,
        )
        batch_op.create_index(
            "ix_knowledge_base_content_document_id",
            ["document_id"],
            unique=False,
        )
        batch_op.create_check_constraint(
            "knowledge_base_content_index_profile",
            "index_profile IN ('structured', 'b0')",
        )
        batch_op.create_foreign_key(None, "kb_node", ["document_id"], ["id"], ondelete="CASCADE")
        batch_op.create_foreign_key(None, "kb_section", ["section_id"], ["id"], ondelete="CASCADE")
    if _is_postgresql():
        op.create_index(
            LEX_INDEX,
            "knowledge_base_content",
            ["lex"],
            unique=False,
            postgresql_using="gin",
        )


def downgrade():
    """Drop the GIN index, the new columns and the three tables of the index."""
    if _is_postgresql():
        op.drop_index(LEX_INDEX, table_name="knowledge_base_content")
    with op.batch_alter_table("knowledge_base_content") as batch_op:
        batch_op.drop_index("ix_knowledge_base_content_document_id")
        batch_op.drop_index("ix_knowledge_base_content_content_hash")
        batch_op.drop_constraint("knowledge_base_content_index_profile", type_="check")
        for name in reversed(NEW_COLUMNS):
            batch_op.drop_column(name)
    op.drop_table("index_build")
    op.drop_table("kb_section")
    op.drop_table("kb_node")
