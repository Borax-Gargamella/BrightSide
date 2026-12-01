"""SQLAlchemy implementation of `MunicipalityDAOInterface`."""

import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session, scoped_session, selectinload

from dao.base import transaction
from dao.municipality_dao_interface import MunicipalityDAOInterface
from errors import DataPersistenceError
from extensions import db
from models.campaign import Campaign, CampaignStatus
from models.municipality import Municipality
from models.package import Package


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

    def get_available_packages(self) -> list[Package]:
        """Return every package, ordered by id."""
        return list(self.session.scalars(select(Package).order_by(Package.id)))

    def save_campaign(
        self, campaign_data: dict, status: CampaignStatus, municipality: Municipality
    ) -> Campaign:
        """Save the campaign and its `campaign_package` rows in one transaction."""
        with transaction(self.session) as session:
            package_ids = set(campaign_data["package_ids"])
            packages = list(
                session.scalars(
                    select(Package).where(Package.id.in_(package_ids)).order_by(Package.id)
                )
            )
            if len(packages) != len(package_ids):
                # A package was removed after the service checked it: save nothing.
                raise DataPersistenceError()
            campaign = Campaign(
                name=campaign_data["name"],
                opening_date=campaign_data["opening_date"],
                closing_date=campaign_data["closing_date"],
                min_enrollments=campaign_data["min_enrollments"],
                status=status,
                municipality=municipality,
                packages=packages,
            )
            session.add(campaign)
        return campaign

    def list_campaigns(self, municipality_id: int) -> list[Campaign]:
        """Return the campaigns of the municipality with their packages."""
        query = (
            select(Campaign)
            .where(Campaign.municipality_id == municipality_id)
            .options(selectinload(Campaign.packages))
            .order_by(Campaign.opening_date.desc(), Campaign.id.desc())
        )
        return list(self.session.scalars(query))

    def update_campaign_statuses(self, today: datetime.date) -> int:
        """Close the expired campaigns, then open the scheduled ones that have started."""
        with transaction(self.session) as session:
            closed = session.execute(
                update(Campaign)
                .where(
                    Campaign.status.in_([CampaignStatus.SCHEDULED, CampaignStatus.OPEN]),
                    Campaign.closing_date < today,
                )
                .values(status=CampaignStatus.CLOSED)
            ).rowcount
            opened = session.execute(
                update(Campaign)
                .where(
                    Campaign.status == CampaignStatus.SCHEDULED,
                    Campaign.opening_date <= today,
                )
                .values(status=CampaignStatus.OPEN)
            ).rowcount
        return closed + opened
