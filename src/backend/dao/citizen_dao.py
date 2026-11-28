"""SQLAlchemy implementation of `CitizenDAOInterface`."""

from sqlalchemy.orm import Session, scoped_session

from dao.citizen_dao_interface import CitizenDAOInterface
from extensions import db


class CitizenDAO(CitizenDAOInterface):
    """Database access of the Citizen Management subsystem.

    Entities (SDD 3.2.2): `Citizen`, `Property`, `EnergySheet`, `Enrollment`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session
