"""SQLAlchemy implementation of `MunicipalityDAOInterface`."""

import datetime

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session, joinedload, scoped_session, selectinload

from dao.base import reading, transaction
from dao.municipality_dao_interface import (
    CAMPAIGN_NOT_EDITABLE_MESSAGE,
    ENROLLMENT_IN_ANOTHER_LOT_MESSAGE,
    LOT_CLOSED_MESSAGE,
    LOT_HAS_OFFERS_MESSAGE,
    MunicipalityDAOInterface,
)
from errors import ConflictError, DataPersistenceError
from extensions import db
from models.campaign import Campaign, CampaignStatus
from models.enrollment import Enrollment, EnrollmentStatus
from models.lot import Lot, LotStatus
from models.municipality import Municipality
from models.offer import Offer
from models.package import Package


class MunicipalityDAO(MunicipalityDAOInterface):
    """Database access of the Municipality Management subsystem.

    Entities (SDD 3.2.2): `Campaign`, `Lot`, `Package`. `save_lot` and `delete_lot` also
    write `Enrollment.lot_id`, so that a lot and its members change in one transaction, and
    count the offers of a saved lot under a lock on its row (issue #46,
    `docs/conventions.md` 1.1). `update_campaign` locks the campaign row in the same way
    before it checks the stored status (issue #75).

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

    def update_campaign(self, campaign: Campaign, package_ids: list[int] | None) -> Campaign:
        """Lock the campaign row, check its stored status, then save the changes."""
        with transaction(self.session) as session:
            with session.no_autoflush:
                # Autoflush off: the changed values are not written before the check.
                status = session.scalar(
                    select(Campaign.status).where(Campaign.id == campaign.id).with_for_update()
                )
                if status in (CampaignStatus.CANCELLED, CampaignStatus.CLOSED):
                    raise ConflictError(CAMPAIGN_NOT_EDITABLE_MESSAGE)
                if package_ids is not None:
                    ids = set(package_ids)
                    packages = list(
                        session.scalars(
                            select(Package).where(Package.id.in_(ids)).order_by(Package.id)
                        )
                    )
                    if len(packages) != len(ids):
                        # A package was removed after the caller checked it: save nothing.
                        raise DataPersistenceError()
                    campaign.packages = packages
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
        """Return the lot with its packages and its campaign with the municipality, or None."""
        query = (
            select(Lot)
            .where(Lot.id == lot_id)
            .options(
                joinedload(Lot.campaign).joinedload(Campaign.municipality),
                selectinload(Lot.packages),
            )
        )
        with reading(self.session):
            return self.session.scalar(query)

    def save_lot(self, lot: Lot, enrollment_ids: list[int]) -> Lot:
        """Save the lot, its packages and the `lot_id` of its enrollments in one transaction."""
        ids = list(dict.fromkeys(enrollment_ids))
        with transaction(self.session) as session:
            if lot.id is not None:
                # An update: lock and check before the flush writes the changed values.
                _lock_changeable_lot(session, lot.id)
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
            if not _lock_changeable_lot(session, lot_id):
                return False
            lot = session.get(Lot, lot_id)
            session.execute(
                update(Enrollment).where(Enrollment.lot_id == lot_id).values(lot_id=None)
            )
            lot.packages.clear()
            session.delete(lot)
        return True


def _lock_changeable_lot(session: Session | scoped_session, lot_id: int) -> bool:
    """Lock the row of a saved lot and check that it can still be changed (RF_GCO_6).

    The row is read `FOR UPDATE`, then the offers of the lot are counted, any status, in the
    same transaction and before anything is written. On PostgreSQL an offer insert takes a
    `FOR KEY SHARE` lock on the lot row through the `offer.lot_id` foreign key, which
    conflicts with `FOR UPDATE`: an offer and a change of its lot are therefore serialized,
    and the offer code needs no change. SQLite ignores `FOR UPDATE` but runs one write
    transaction at a time. Autoflush is off, so the changed values of the lot are not
    written before the check.

    Returns:
        False when the lot does not exist, True when it can be changed.

    Raises:
        ConflictError: The lot is no longer `OPEN`, or has received an offer.
    """
    with session.no_autoflush:
        status = session.scalar(select(Lot.status).where(Lot.id == lot_id).with_for_update())
        if status is None:
            return False
        if status is not LotStatus.OPEN:
            raise ConflictError(LOT_CLOSED_MESSAGE)
        offers = session.scalar(
            select(func.count()).select_from(Offer).where(Offer.lot_id == lot_id)
        )
        if offers:
            raise ConflictError(LOT_HAS_OFFERS_MESSAGE)
    return True
