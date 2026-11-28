"""SQLAlchemy implementation of `AssistantDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.assistant_dao_interface import AssistantDAOInterface
from extensions import db


class AssistantDAO(AssistantDAOInterface):
    """Database access of the AI Assistant Management subsystem.

    Entities (SDD 3.2.2): `Conversation`, `Question`, `Answer`, `KnowledgeBaseContent`,
    `OfficeContact`, `StaticFaq`, and the pgvector search on the knowledge base.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session
