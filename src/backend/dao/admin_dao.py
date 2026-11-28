"""SQLAlchemy implementation of `AdminDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.admin_dao_interface import AdminDAOInterface
from extensions import db


class AdminDAO(AdminDAOInterface):
    """Database access of the Admin Management subsystem.

    Entities (SDD 3.2.2): `Region`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session
