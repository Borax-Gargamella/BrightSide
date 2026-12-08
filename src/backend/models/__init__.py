"""Entity models from the RAD class diagram (`docs/conventions.md` section 2.2).

Importing this package registers every model on `db.metadata`, which the migrations need.
"""

from models.answer import Answer
from models.associations import answer_content, campaign_package, lot_package
from models.campaign import Campaign, CampaignStatus
from models.citizen import Citizen, IseeBand
from models.conversation import Conversation
from models.credentials import Credentials, Role
from models.energy_sheet import EnergySheet
from models.enrollment import Enrollment, EnrollmentStatus
from models.index_build import IndexBuild
from models.installer import Installer
from models.kb_node import KbNode
from models.kb_section import KbSection
from models.knowledge_base_content import KnowledgeBaseContent
from models.lot import Lot, LotStatus
from models.municipality import Municipality
from models.offer import Offer, OfferStatus
from models.office_contact import OfficeContact
from models.package import Package
from models.property import Property
from models.question import Question, QuestionCategory
from models.region import Region
from models.static_faq import StaticFaq
from models.types import VectorEmbedding

__all__ = [
    "Answer",
    "Campaign",
    "CampaignStatus",
    "Citizen",
    "Conversation",
    "Credentials",
    "EnergySheet",
    "Enrollment",
    "EnrollmentStatus",
    "IndexBuild",
    "Installer",
    "IseeBand",
    "KbNode",
    "KbSection",
    "KnowledgeBaseContent",
    "Lot",
    "LotStatus",
    "Municipality",
    "Offer",
    "OfferStatus",
    "OfficeContact",
    "Package",
    "Property",
    "Question",
    "QuestionCategory",
    "Region",
    "Role",
    "StaticFaq",
    "VectorEmbedding",
    "answer_content",
    "campaign_package",
    "lot_package",
]
