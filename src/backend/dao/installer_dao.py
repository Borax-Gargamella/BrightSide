"""SQLAlchemy implementation of `InstallerDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.installer_dao_interface import InstallerDAOInterface
from extensions import db


class InstallerDAO(InstallerDAOInterface):
    """Database access of the Installer Management subsystem.

    Entities (SDD 3.2.2): `Offer`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session
