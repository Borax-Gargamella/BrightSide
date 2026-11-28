"""Association tables of the many-to-many links of the class diagram."""

from sqlalchemy import Column, ForeignKey, Table

from extensions import db

# Campaign "admits" Package.
campaign_package = Table(
    "campaign_package",
    db.metadata,
    Column("campaign_id", ForeignKey("campaign.id"), primary_key=True),
    Column("package_id", ForeignKey("package.id"), primary_key=True),
)

# Lot "requires" Package.
lot_package = Table(
    "lot_package",
    db.metadata,
    Column("lot_id", ForeignKey("lot.id"), primary_key=True),
    Column("package_id", ForeignKey("package.id"), primary_key=True),
)

# Answer "cites" KnowledgeBaseContent.
answer_content = Table(
    "answer_content",
    db.metadata,
    Column("answer_id", ForeignKey("answer.id"), primary_key=True),
    Column("content_id", ForeignKey("knowledge_base_content.id"), primary_key=True),
)
