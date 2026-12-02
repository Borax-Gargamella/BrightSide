"""SQLAlchemy implementation of `RegionDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.region_dao_interface import RegionDAOInterface
from extensions import db
from models.municipality import Municipality


class RegionDAO(RegionDAOInterface):
    """Database access of the Region Management subsystem.

    Entities (SDD 3.2.2): `Municipality`, `Installer`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session

    def get_authenticated_municipality(self, municipality_id: int) -> Municipality | None:
        """Return the municipality with this id, or None."""
        return self.session.get(Municipality, municipality_id)
