"""SQLAlchemy implementation of `CitizenDAOInterface`."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, scoped_session

from dao.base import reading, transaction
from dao.citizen_dao_interface import CitizenDAOInterface
from extensions import db
from models.citizen import Citizen, IseeBand
from models.credentials import Credentials
from models.energy_sheet import EnergySheet
from models.enrollment import Enrollment, EnrollmentStatus
from models.package import Package
from models.property import Property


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

    def save_citizen(self, citizen: Citizen) -> Citizen:
        """Save the changes of a citizen and of its credentials in one transaction."""
        with transaction(self.session) as session:
            session.add(citizen)
            session.add(citizen.credentials)
        return citizen

    def count_lot_enrollments(self, lot_ids: list[int]) -> dict[int, dict[str, int]]:
        """Count the active enrollments of each lot by package name."""
        query = (
            select(Enrollment.lot_id, Package.name, func.count(Enrollment.id))
            .join(Enrollment.package)
            .where(Enrollment.lot_id.in_(lot_ids), Enrollment.status == EnrollmentStatus.ACTIVE)
            .group_by(Enrollment.lot_id, Package.name)
        )
        counts: dict[int, dict[str, int]] = {}
        with reading(self.session):
            for lot_id, package, count in self.session.execute(query):
                counts.setdefault(lot_id, {})[package] = count
        return counts

    def list_properties(self, citizen_id: int) -> list[Property]:
        """Return the properties of a citizen, in the order they were added."""
        query = select(Property).where(Property.citizen_id == citizen_id).order_by(Property.id)
        return list(self.session.scalars(query))

    def get_property(self, property_id: int) -> Property | None:
        """Return a property, or None when no property has this id."""
        return self.session.get(Property, property_id)

    def get_property_data(self, property_id: int) -> Property | None:
        """Return the property whose energy sheet is generated, or None (SD_GCI_15)."""
        return self.get_property(property_id)

    def get_authenticated_citizen(self, citizen_id: int) -> Citizen | None:
        """Return the citizen of the access token, or None (SD_GCI_15, 4.1)."""
        with reading(self.session):
            return self.session.get(Citizen, citizen_id)

    def save_energy_sheet(
        self, property_data: dict, property: Property, citizen: Citizen
    ) -> EnergySheet:
        """Save a new energy sheet of the property and the citizen in one transaction.

        The sheet is linked by the ids, so that a refused write leaves nothing in the
        `energy_sheets` of the property.
        """
        sheet = EnergySheet(
            generation_date=property_data["generation_date"],
            system_size=property_data["system_size"],
            battery_benefit=None,
            incentives=None,
            rec_zone=None,
            property_id=property.id,
            citizen_id=citizen.id,
        )
        with transaction(self.session) as session:
            session.add(sheet)
        return sheet

    def get_energy_sheet(self, energy_sheet_id: int) -> EnergySheet | None:
        """Return an energy sheet with its property, or None."""
        query = (
            select(EnergySheet)
            .where(EnergySheet.id == energy_sheet_id)
            .options(joinedload(EnergySheet.property))
        )
        with reading(self.session):
            return self.session.scalars(query).first()

    def save_property(self, property: Property) -> Property:
        """Save a new property, or the changes of one read with `get_property`."""
        with transaction(self.session) as session:
            session.add(property)
        return property

    def delete_property(self, property_id: int) -> bool:
        """Delete a property; False when it does not exist.

        The row is read again from the database with `SELECT ... FOR UPDATE`, not taken
        from the objects already in the session: a property deleted by another request
        after the service read it gives False (404), not a delete of no rows (PR #55
        review). A property with energy sheets is still refused (`DataPersistenceError`).
        """
        query = (
            select(Property)
            .where(Property.id == property_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        with transaction(self.session) as session:
            property = session.scalar(query)
            if property is None:
                return False
            session.delete(property)
        return True

    def list_municipality_ids(self, citizen_id: int) -> list[int]:
        """Return the municipalities of the citizen's properties, each once."""
        query = (
            select(Property.municipality_id)
            .where(Property.citizen_id == citizen_id, Property.municipality_id.is_not(None))
            .distinct()
            .order_by(Property.municipality_id)
        )
        with reading(self.session):
            return list(self.session.scalars(query))

    def count_campaign_enrollments(self, campaign_ids: list[int]) -> dict[int, int]:
        """Count the active enrollments of each campaign."""
        query = (
            select(Enrollment.campaign_id, func.count(Enrollment.id))
            .where(
                Enrollment.campaign_id.in_(campaign_ids),
                Enrollment.status == EnrollmentStatus.ACTIVE,
            )
            .group_by(Enrollment.campaign_id)
        )
        with reading(self.session):
            return {campaign_id: count for campaign_id, count in self.session.execute(query)}

    def list_energy_sheets(self, citizen_id: int) -> list[EnergySheet]:
        """Return the citizen's energy sheets with their property, the latest first."""
        query = (
            select(EnergySheet)
            .where(EnergySheet.citizen_id == citizen_id)
            .options(joinedload(EnergySheet.property).joinedload(Property.municipality))
            .order_by(EnergySheet.generation_date.desc(), EnergySheet.id.desc())
        )
        with reading(self.session):
            return list(self.session.scalars(query))

    def enrollment_exists(self, energy_sheet_id: int, campaign_id: int) -> bool:
        """Tell whether an active enrollment of the campaign uses the energy sheet."""
        query = select(Enrollment.id).where(
            Enrollment.energy_sheet_id == energy_sheet_id,
            Enrollment.campaign_id == campaign_id,
            Enrollment.status == EnrollmentStatus.ACTIVE,
        )
        with reading(self.session):
            return self.session.scalars(query).first() is not None

    def save_enrollment(self, enrollment: Enrollment) -> Enrollment:
        """Save the enrollment in one transaction."""
        with transaction(self.session) as session:
            session.add(enrollment)
        return enrollment

    def list_enrollments(self, citizen_id: int) -> list[Enrollment]:
        """Return the citizen's enrollments with campaign and package, the latest first."""
        query = (
            select(Enrollment)
            .where(Enrollment.citizen_id == citizen_id)
            .options(joinedload(Enrollment.campaign), joinedload(Enrollment.package))
            .order_by(Enrollment.enrollment_date.desc(), Enrollment.id.desc())
        )
        with reading(self.session):
            return list(self.session.scalars(query))

    def list_campaign_enrollments(self, campaign_id: int) -> list[Enrollment]:
        """Return every enrollment of the campaign with its relations, the latest first."""
        query = (
            select(Enrollment)
            .where(Enrollment.campaign_id == campaign_id)
            .options(
                joinedload(Enrollment.package),
                joinedload(Enrollment.citizen),
                joinedload(Enrollment.energy_sheet).joinedload(EnergySheet.property),
            )
            .order_by(Enrollment.enrollment_date.desc(), Enrollment.id.desc())
        )
        with reading(self.session):
            return list(self.session.scalars(query))
