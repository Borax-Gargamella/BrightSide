"""SQLAlchemy implementation of `InstallerDAOInterface`."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, scoped_session

from dao.base import reading, transaction
from dao.installer_dao_interface import InstallerDAOInterface
from extensions import db
from models.offer import Offer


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

    def get_offer(self, installer_id: int, lot_id: int) -> Offer | None:
        """Return the offer of the installer for the lot, or None."""
        query = select(Offer).where(Offer.installer_id == installer_id, Offer.lot_id == lot_id)
        with reading(self.session):
            return self.session.scalar(query)

    def count_offers(self, lot_id: int) -> int:
        """Return how many offers the lot has, withdrawn ones included."""
        query = select(func.count()).select_from(Offer).where(Offer.lot_id == lot_id)
        with reading(self.session):
            return self.session.scalar(query) or 0

    def save_offer(self, offer: Offer) -> Offer:
        """Save the offer inside `transaction()` and return it."""
        with transaction(self.session) as session:
            session.add(offer)
        return offer
