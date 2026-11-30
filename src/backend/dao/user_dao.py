"""SQLAlchemy implementation of `UserDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.user_dao_interface import UserDAOInterface
from extensions import db


class UserDAO(UserDAOInterface):
    """Database access of the User Management subsystem.

    Entities (SDD 3.2.2): `Credentials`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session
