"""SQLAlchemy implementation of `MunicipalityDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.municipality_dao_interface import MunicipalityDAOInterface
from extensions import db


class MunicipalityDAO(MunicipalityDAOInterface):
    """Database access of the Municipality Management subsystem.

    Entities (SDD 3.2.2): `Campaign`, `Lot`, `Package`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session
