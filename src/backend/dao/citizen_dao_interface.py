"""Persistence interface of the Citizen Management subsystem (GCI)."""

from abc import ABC, abstractmethod

from models.citizen import Citizen, IseeBand
from models.credentials import Credentials
from models.energy_sheet import EnergySheet
from models.enrollment import Enrollment
from models.property import Property


class CitizenDAOInterface(ABC):
    """Operations of `CitizenController` on its entities.

    Entities (SDD 3.2.2): `Citizen`, `Property`, `EnergySheet`, `Enrollment`.
    Each feature issue adds its methods here and in `CitizenDAO`.
    """

    @abstractmethod
    def email_exists(self, email: str) -> bool:
        """Tell whether a citizen already uses this e-mail.

        Args:
            email: The e-mail, compared as written.

        Returns:
            True when a citizen has this e-mail.
        """

    @abstractmethod
    def create_citizen(self, citizen_data: dict, credentials: Credentials) -> Citizen:
        """Save a new citizen and its new credentials in one transaction (RF_GCI_12).

        Either both are saved or neither is, so no credentials are left without a citizen.

        Args:
            citizen_data: `{"first_name", "last_name", "email", "isee_band"}`; `isee_band`
                is an `IseeBand` or None.
            credentials: The unsaved credentials of the citizen
                (`UserController.new_credentials`).

        Returns:
            The saved citizen, with its id.

        Raises:
            DataPersistenceError: The database refused the writes, for example because the
                e-mail or the username is already used.
        """

    @abstractmethod
    def update_isee_band(self, citizen_id: int, isee_band: IseeBand | None) -> bool:
        """Change the ISEE band of a citizen (RF_GCI_3).

        Args:
            citizen_id: The id of the citizen.
            isee_band: The new band, or None when the citizen prefers not to say.

        Returns:
            False when no citizen has this id.

        Raises:
            DataPersistenceError: The database refused the write.
        """

    @abstractmethod
    def save_citizen(self, citizen: Citizen) -> Citizen:
        """Save the changes of a citizen and of its credentials in one transaction (issue #49).

        Either both are saved or neither is, so the username always follows the e-mail
        (RF_GCI_11, RF_GCI_13).

        Args:
            citizen: A citizen read with `get_authenticated_citizen`, changed by the caller,
                with its `credentials` (username and password hash).

        Returns:
            The saved citizen.

        Raises:
            DataPersistenceError: The database refused the writes, for example because the
                e-mail or the username is already used; nothing is saved.
        """

    @abstractmethod
    def count_lot_enrollments(self, lot_ids: list[int]) -> dict[int, dict[str, int]]:
        """Count the active enrollments of each lot by package (UC_GI_1, step 4).

        Args:
            lot_ids: The lots to count.

        Returns:
            `{lot_id: {package name: number of active enrollments}}`; a lot or a package
            with no active enrollment is left out.

        Raises:
            DatabaseConnectionError: The database cannot be read (UC_GI_1, flow 2.b1).
        """

    @abstractmethod
    def list_properties(self, citizen_id: int) -> list[Property]:
        """Return the properties of a citizen (RF_GCI_1).

        Args:
            citizen_id: The id of the citizen.

        Returns:
            The properties in the order they were added; empty when there are none.
        """

    @abstractmethod
    def get_property(self, property_id: int) -> Property | None:
        """Return a property, whoever owns it (RF_GCI_1).

        Args:
            property_id: The id of the property.

        Returns:
            The property, or None when no property has this id.
        """

    @abstractmethod
    def get_property_data(self, property_id: int) -> Property | None:
        """Return the property whose energy sheet is generated (UC_GCI_15, step 2).

        Name of SD_GCI_15; the same read as `get_property` (issue #48).

        Args:
            property_id: The id of the property.

        Returns:
            The property, whoever owns it, or None when no property has this id.
        """

    @abstractmethod
    def get_authenticated_citizen(self, citizen_id: int) -> Citizen | None:
        """Return the logged-in citizen (UC_GCI_15, step 4.1).

        Args:
            citizen_id: The `user_id` of the access token, which SD_GCI_15 does not show.

        Returns:
            The citizen, or None when no citizen has this id.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def save_energy_sheet(
        self, property_data: dict, property: Property, citizen: Citizen
    ) -> EnergySheet:
        """Save a new energy sheet of a property and a citizen in one transaction (step 4.4).

        Args:
            property_data: `{"generation_date", "system_size"}` and the data of the property;
                `battery_benefit`, `incentives` and `rec_zone` are saved empty.
            property: The property of the sheet.
            citizen: The citizen of the sheet.

        Returns:
            The saved energy sheet, with its id.

        Raises:
            DataPersistenceError: The database refused the write; nothing is saved (4.b1).
        """

    @abstractmethod
    def get_energy_sheet(self, energy_sheet_id: int) -> EnergySheet | None:
        """Return an energy sheet with its property loaded, whoever owns it (issue #48).

        Args:
            energy_sheet_id: The id of the energy sheet.

        Returns:
            The energy sheet, or None when no sheet has this id.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def save_property(self, property: Property) -> Property:
        """Save a new property, or the changes of one read with `get_property` (RF_GCI_1).

        Args:
            property: The property to save.

        Returns:
            The saved property, with its id.

        Raises:
            DataPersistenceError: The database refused the write; nothing is saved.
        """

    @abstractmethod
    def delete_property(self, property_id: int) -> bool:
        """Delete a property (RF_GCI_1).

        Args:
            property_id: The id of the property.

        Returns:
            False when no property has this id.

        Raises:
            DataPersistenceError: The database refused the write, for example because the
                property has energy sheets; nothing is deleted.
        """

    @abstractmethod
    def list_municipality_ids(self, citizen_id: int) -> list[int]:
        """Return the municipalities of a citizen's properties (RF_GCI_4).

        The municipalities of a citizen are those of their properties (PMs, 02/12/2026); a
        property without a municipality is left out.

        Args:
            citizen_id: The citizen.

        Returns:
            The ids of the municipalities, each once, in increasing order.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def count_campaign_enrollments(self, campaign_ids: list[int]) -> dict[int, int]:
        """Count the active enrollments of each campaign (RF_GCI_4, "Adesioni" of the app).

        Args:
            campaign_ids: The campaigns to count.

        Returns:
            `{campaign_id: number of active enrollments}`; a campaign with none is left out.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def list_energy_sheets(self, citizen_id: int) -> list[EnergySheet]:
        """Return the energy sheets of a citizen, the latest first (RF_GCI_5).

        Args:
            citizen_id: The citizen.

        Returns:
            The sheets with their property and its municipality loaded.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def enrollment_exists(self, energy_sheet_id: int, campaign_id: int) -> bool:
        """Tell whether an energy sheet is already in an active enrollment of a campaign.

        Args:
            energy_sheet_id: The energy sheet.
            campaign_id: The campaign.

        Returns:
            True when an active enrollment of the campaign uses the sheet.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def save_enrollment(self, enrollment: Enrollment) -> Enrollment:
        """Save a new enrollment (RF_GCI_5).

        Args:
            enrollment: The unsaved enrollment, with citizen, campaign, package and energy
                sheet ids, date and status.

        Returns:
            The saved enrollment, with its id.

        Raises:
            DataPersistenceError: The database refused the write.
        """

    @abstractmethod
    def list_enrollments(self, citizen_id: int) -> list[Enrollment]:
        """Return the enrollments of a citizen, the latest first (RF_GCI_5).

        Args:
            citizen_id: The citizen.

        Returns:
            The enrollments with their campaign and package loaded.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def list_campaign_enrollments(self, campaign_id: int) -> list[Enrollment]:
        """Return every enrollment of a campaign, the latest first (RF_GCO_4).

        Enrollments of any status are returned, ordered by enrollment date and then id,
        both descending.

        Args:
            campaign_id: The campaign.

        Returns:
            The enrollments with their package, citizen, energy sheet and the property of
            the sheet loaded; an enrollment without an energy sheet is kept. Empty when the
            campaign has none.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
