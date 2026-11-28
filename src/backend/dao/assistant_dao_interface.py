"""Persistence interface of the AI Assistant Management subsystem (GAI)."""

from abc import ABC


class AssistantDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `AssistantController` on its entities.

    Entities (SDD 3.2.2): `Conversation`, `Question`, `Answer`, `KnowledgeBaseContent`,
    `OfficeContact`, `StaticFaq`, and the pgvector search on the knowledge base.
    Empty for now: each feature issue adds its methods here and in `AssistantDAO`.
    """
