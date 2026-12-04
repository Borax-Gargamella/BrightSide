"""SQLAlchemy implementation of `MunicipalityDAOInterface`."""

import datetime

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, joinedload, scoped_session, selectinload

from dao.base import reading, transaction
from dao.municipality_dao_interface import (
    ENROLLMENT_IN_ANOTHER_LOT_MESSAGE,
    MunicipalityDAOInterface,
)
from errors import ConflictError, DataPersistenceError
from extensions import db
from models.campaign import Campaign, CampaignStatus
from models.enrollment import Enrollment, EnrollmentStatus
from models.lot import Lot
from models.municipality import Municipality
from models.package import Package


class MunicipalityDAO(MunicipalityDAOInterface):
    """Database access of the Municipality Management subsystem.

    Entities (SDD 3.2.2): `Campaign`, `Lot`, `Package`. `save_lot` and `delete_lot` also
    write `Enrollment.lot_id`, so that a lot and its members change in one transaction
    (issue #46, `docs/conventions.md` 1.1).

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

    def list_open_campaigns_in_provinces(
        self, region_id: int, provinces: list[str]
    ) -> list[Campaign]:
        """Return the open campaigns of the region's municipalities in the provinces."""
        query = (
            select(Campaign)
            .join(Campaign.municipality)
            .where(
                Campaign.status == CampaignStatus.OPEN,
                Municipality.region_id == region_id,
                Municipality.province.in_(provinces),
            )
            .options(joinedload(Campaign.municipality), selectinload(Campaign.lots))
            .order_by(Campaign.closing_date, Campaign.name, Campaign.id)
        )
        with reading(self.session):
            return list(self.session.scalars(query))

    def get_campaign(self, campaign_id: int) -> Campaign | None:
        """Return the campaign with its municipality and packages, or None."""
        query = (
            select(Campaign)
            .where(Campaign.id == campaign_id)
            .options(joinedload(Campaign.municipality), selectinload(Campaign.packages))
        )
        with reading(self.session):
            return self.session.scalar(query)

    def list_lots(self, campaign_id: int) -> list[Lot]:
        """Return the lots of the campaign with their packages, in the order they were formed."""
        query = (
            select(Lot)
            .where(Lot.campaign_id == campaign_id)
            .options(selectinload(Lot.packages))
            .order_by(Lot.id)
        )
        with reading(self.session):
            return list(self.session.scalars(query))

    def list_open_campaigns(self, municipality_id: int) -> list[Campaign]:
        """Return the open campaigns of the municipality with their packages."""
        query = (
            select(Campaign)
            .where(
                Campaign.municipality_id == municipality_id,
                Campaign.status == CampaignStatus.OPEN,
            )
            .options(joinedload(Campaign.municipality), selectinload(Campaign.packages))
            .order_by(Campaign.closing_date, Campaign.name, Campaign.id)
        )
        with reading(self.session):
            return list(self.session.scalars(query))

    def get_lot(self, lot_id: int) -> Lot | None:
        """Return the lot with its campaign and packages, or None."""
        query = (
            select(Lot)
            .where(Lot.id == lot_id)
            .options(joinedload(Lot.campaign), selectinload(Lot.packages))
        )
        with reading(self.session):
            return self.session.scalar(query)

    def save_lot(self, lot: Lot, enrollment_ids: list[int]) -> Lot:
        """Save the lot, its packages and the `lot_id` of its enrollments in one transaction."""
        ids = list(dict.fromkeys(enrollment_ids))
        with transaction(self.session) as session:
            session.add(lot)
            session.flush()
            session.execute(
                update(Enrollment)
                .where(Enrollment.lot_id == lot.id, Enrollment.id.not_in(ids))
                .values(lot_id=None)
            )
            joined = session.execute(
                update(Enrollment)
                .where(
                    Enrollment.id.in_(ids),
                    Enrollment.campaign_id == lot.campaign_id,
                    Enrollment.status == EnrollmentStatus.ACTIVE,
                    or_(Enrollment.lot_id.is_(None), Enrollment.lot_id == lot.id),
                )
                .values(lot_id=lot.id)
            ).rowcount
            if joined != len(ids):
                # Another lot took an enrollment after the caller's checks: save nothing.
                raise ConflictError(ENROLLMENT_IN_ANOTHER_LOT_MESSAGE, fields=["enrollment_ids"])
        return lot

    def delete_lot(self, lot_id: int) -> bool:
        """Free the enrollments of the lot, then delete it with its `lot_package` rows."""
        with transaction(self.session) as session:
            lot = session.get(Lot, lot_id)
            if lot is None:
                return False
            session.execute(
                update(Enrollment).where(Enrollment.lot_id == lot_id).values(lot_id=None)
            )
            lot.packages.clear()
            session.delete(lot)
        return True
