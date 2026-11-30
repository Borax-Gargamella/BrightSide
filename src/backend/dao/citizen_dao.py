"""SQLAlchemy implementation of `CitizenDAOInterface`."""

from sqlalchemy import select
from sqlalchemy.orm import Session, scoped_session

from dao.base import transaction
from dao.citizen_dao_interface import CitizenDAOInterface
from extensions import db
from models.citizen import Citizen, IseeBand
from models.credentials import Credentials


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

    def email_exists(self, email: str) -> bool:
        """Tell whether a citizen already uses this e-mail."""
        return (
            self.session.scalars(select(Citizen.id).where(Citizen.email == email)).first()
            is not None
        )

    def create_citizen(self, citizen_data: dict, credentials: Credentials) -> Citizen:
        """Save a new citizen and its new credentials in one transaction."""
        citizen = Citizen(
            first_name=citizen_data["first_name"],
            last_name=citizen_data["last_name"],
            email=citizen_data["email"],
            isee_band=citizen_data["isee_band"],
            credentials=credentials,
        )
        with transaction(self.session) as session:
            session.add(citizen)
        return citizen

    def update_isee_band(self, citizen_id: int, isee_band: IseeBand | None) -> bool:
        """Change the ISEE band of a citizen; False when it does not exist."""
        with transaction(self.session) as session:
            citizen = session.get(Citizen, citizen_id)
            if citizen is None:
                return False
            citizen.isee_band = isee_band
        return True
