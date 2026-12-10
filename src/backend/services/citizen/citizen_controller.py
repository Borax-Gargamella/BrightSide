"""Facade of the Citizen Management subsystem.

Registration and ISEE band (RF_GCI_12, RF_GCI_3), profile and credentials (RF_GCI_13,
RF_GCI_11), properties (RF_GCI_1), yearly consumption (RF_GCI_2), size of the photovoltaic
system (RF_GCI_7), campaigns of the citizen's municipalities (RF_GCI_4) and the enrollments
in them (RF_GCI_5), read by the municipality too (RF_GCO_4, RF_GCO_6).
"""

import math
import re

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import (
    ConflictError,
    DataPersistenceError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
    UnauthorizedError,
)
from external.map_service_client import MapServiceClient
from external.map_service_client_interface import MapServiceClientInterface
from external.pvgis_client import PvgisClient
from models.campaign import Campaign, CampaignStatus
from models.citizen import Citizen, IseeBand
from models.credentials import Role
from models.energy_sheet import EnergySheet
from models.enrollment import Enrollment, EnrollmentStatus
from models.property import Property
from services.citizen.plant_calculation_service import PlantCalculationService
from services.municipality.clock import Clock, today_in_rome
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController
from services.user.user_controller import WRONG_PASSWORD_MESSAGE, UserController

DUPLICATE_EMAIL_MESSAGE = "Indirizzo e-mail già registrato"
PASSWORD_MESSAGE = "La password deve avere da 8 a 128 caratteri, con almeno una lettera e una cifra"
"""Message when the password is the only invalid field (PR #53 review)."""
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
"""Longest password accepted: hashing a longer one would only cost CPU (PR #53 review)."""
MAX_LENGTH = 255
"""Longest name or e-mail the database accepts (`String(255)`)."""

PROFILE_UPDATED_MESSAGE = "Dati personali aggiornati con successo"
"""Success message of RF_GCI_13 (issue #49)."""

CREDENTIALS_UPDATED_MESSAGE = "Credenziali aggiornate con successo"
"""Success message of RF_GCI_11 (issue #49)."""

CURRENT_PASSWORD_MESSAGE = "Inserire la password attuale"
"""Message when the current password is the only invalid field (issue #49)."""

NOTHING_TO_CHANGE_MESSAGE = "Inserire una nuova email o una nuova password"
"""Credentials sent with neither a new password nor a different e-mail (issue #49)."""
MAX_CONSUMPTION = 100_000
"""Highest yearly consumption accepted, in kWh (issue #16)."""

CAMPAIGN_NOT_AVAILABLE_MESSAGE = "Campagna non disponibile nei tuoi Comuni"
"""A campaign that does not exist, or of a municipality where the citizen owns no property."""

CAMPAIGN_NOT_OPEN_MESSAGE = "Campagna non disponibile: non è aperta, tornare all'elenco"
"""The details of a scheduled or cancelled campaign, as for the installers (issue #45)."""

CAMPAIGN_NOT_OPEN_FOR_ENROLLMENT_MESSAGE = "La campagna non è aperta alle adesioni"
"""Joining a campaign that is not open (issue #39)."""

ENROLLMENT_MESSAGE = "Adesione registrata con successo"
"""Success message of RF_GCI_5 (issue #39)."""

ALREADY_ENROLLED_MESSAGE = "Hai già aderito a questa campagna con questa scheda energetica"
"""One enrollment per energy sheet and campaign (issue #39)."""

ENROLLMENT_FIELDS_MESSAGE = "Selezionare un pacchetto e una scheda energetica"
"""Package and energy sheet both missing or invalid."""

ENROLLMENT_FIELD_MESSAGES = {
    "campaign_id": "Campagna non valida, tornare all'elenco",
    "package_id": "Selezionare un pacchetto",
    "energy_sheet_id": "Selezionare una scheda energetica",
}
"""Message when only this field is missing or is not an id."""

PACKAGE_NOT_ADMITTED_MESSAGE = (
    "Pacchetto non ammesso dalla campagna, selezionarne uno tra quelli elencati"
)
"""A package that the campaign does not admit."""

ENERGY_SHEET_NOT_FOUND_MESSAGE = "Scheda energetica non valida, selezionarne una tra le tue"
"""An energy sheet that does not exist or belongs to another citizen."""

ENERGY_SHEET_OTHER_MUNICIPALITY_MESSAGE = (
    "La scheda energetica deve riguardare un immobile nel Comune della campagna"
)
"""An energy sheet of a property outside the municipality of the campaign (issue #39)."""

VISIBLE_STATUSES = (CampaignStatus.OPEN, CampaignStatus.CLOSED)
"""Statuses whose details are shown: an open campaign, or one that closed while the citizen
was reading the list (SCD_GCO_1)."""

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
_LETTER = re.compile(r"[^\W\d_]")
_DIGIT = re.compile(r"\d")

ROOF_TYPES = ("a falda", "piano", "a shed")
"""Values of `Property.roof_type` (issue #15, the ones `external/pvgis_client.py` accepts)."""

ROOF_ORIENTATIONS = (
    "nord",
    "nord-est",
    "est",
    "sud-est",
    "sud",
    "sud-ovest",
    "ovest",
    "nord-ovest",
)
"""Values of `Property.roof_orientation` (issue #15, accepted by `external/pvgis_client.py`)."""


class CitizenController:
    """Registers citizens, keeps their ISEE band and properties, shows them their campaigns.

    Attributes:
        dao: Persistence interface of the Citizen Management subsystem.
        user_controller: Creates and deletes the credentials of the citizen.
        region_controller: Reads the municipality of a property (Region Management).
        map_service: Finds the coordinates of the address of a property.
        municipality_controller: Reads the campaigns, which belong to Municipality
            Management (SDD 3.2.2), and brings their statuses up to date.
        clock: Returns the date of today in Europe/Rome.
        plant_service: Sizes the photovoltaic system of a property.
    """

    def __init__(
        self,
        dao: CitizenDAOInterface,
        user_controller: UserController,
        region_controller: RegionController | None = None,
        map_service: MapServiceClientInterface | None = None,
        municipality_controller: MunicipalityController | None = None,
        clock: Clock = today_in_rome,
        plant_service: PlantCalculationService | None = None,
    ) -> None:
        """Create the controller.

        Args:
            dao: Where the citizens are saved.
            user_controller: The `UserController` that owns the credentials (SDD 3.2.2).
            region_controller: The `RegionController` of the municipalities; one on the
                database of the request when None.
            map_service: The map service connector; `MapServiceClient` when None.
            municipality_controller: The facade of Municipality Management; one on the
                database of the request, with `clock`, when None.
            clock: Returns the date of today; the tests pass one with a fixed date.
            plant_service: The calculation of RF_GCI_7; when None, one on `PvgisClient`.
        """
        self.dao = dao
        self.user_controller = user_controller
        self.region_controller = region_controller or RegionController.default()
        self.map_service = map_service or MapServiceClient()
        self.municipality_controller = (
            municipality_controller
            if municipality_controller is not None
            else MunicipalityController.default(clock)
        )
        self.clock = clock
        self.plant_service = plant_service or PlantCalculationService(PvgisClient())

    def register(
        self,
        first_name: str | None,
        last_name: str | None,
        email: str | None,
        password: str | None,
        isee_band: str | None,
    ) -> dict:
        """Register a citizen, who can then log in with e-mail and password (RF_GCI_12).

        Names and e-mail are saved without the spaces around them, the e-mail in lower case.
        The credentials and the citizen are saved in one transaction. When two requests with
        the same e-mail arrive together, the database refuses the second one and it gets a
        `ConflictError` like any other duplicate.

        Args:
            first_name: Required.
            last_name: Required.
            email: Required, a valid e-mail not used by any account, in any case; it is the
                username.
            password: Required, 8 to 128 characters with a letter and a digit.
            isee_band: The name of an `IseeBand`, or None when the citizen prefers not to say.

        Returns:
            `{"citizen_id"}`.

        Raises:
            InvalidDataError: Missing or invalid fields, listed in `fields`; when only the
                password is invalid, the message says the password rule.
            ConflictError: The e-mail is already registered (`fields == ["email"]`).
            DataPersistenceError: The database refused the writes.
        """
        first_name, last_name, email = (_clean(value) for value in (first_name, last_name, email))
        email = email.lower() if email is not None else None
        invalid = [
            name
            for name, value in (("first_name", first_name), ("last_name", last_name))
            if not value or len(value) > MAX_LENGTH
        ]
        if not email or len(email) > MAX_LENGTH or not _EMAIL.fullmatch(email):
            invalid.append("email")
        if not _is_strong(password):
            invalid.append("password")
        try:
            band = _isee_band(isee_band)
        except InvalidDataError:
            invalid.append("isee_band")
        if invalid == ["password"]:
            raise InvalidDataError(PASSWORD_MESSAGE, fields=invalid)
        if invalid:
            raise InvalidDataError(fields=invalid)

        if self._email_used(email):
            raise ConflictError(DUPLICATE_EMAIL_MESSAGE, fields=["email"])

        credentials, _ = self.user_controller.new_credentials(email, Role.CITIZEN, password)
        citizen_data = {
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "isee_band": band,
        }
        try:
            citizen = self.dao.create_citizen(citizen_data, credentials)
        except DataPersistenceError as error:
            # Another request saved the same e-mail between the check and the write.
            if self._email_used(email):
                raise ConflictError(DUPLICATE_EMAIL_MESSAGE, fields=["email"]) from error
            raise
        return {"citizen_id": citizen.id}

    def _email_used(self, email: str) -> bool:
        """Tell whether a citizen or the credentials of any account already use the e-mail."""
        return self.dao.email_exists(email) or self.user_controller.username_exists(email)

    def update_isee_band(self, citizen_id: int, isee_band: str | None) -> dict:
        """Change the ISEE band of a citizen (RF_GCI_3).

        Args:
            citizen_id: The id of the logged-in citizen.
            isee_band: The name of an `IseeBand`, or None when the citizen prefers not to say.

        Returns:
            `{"isee_band"}`, the name of the saved band or None.

        Raises:
            InvalidDataError: `isee_band` is not an `IseeBand` (`fields == ["isee_band"]`).
            UnauthorizedError: No citizen has this id any more.
            DataPersistenceError: The database refused the write.
        """
        band = _isee_band(isee_band)
        if not self.dao.update_isee_band(citizen_id, band):
            raise UnauthorizedError()
        return {"isee_band": band.value if band is not None else None}

    def get_profile(self, citizen_id: int) -> dict:
        """Return the profile data of a citizen (RF_GCI_13, issue #49).

        Args:
            citizen_id: The id of the logged-in citizen.

        Returns:
            `{"first_name", "last_name", "email", "isee_band"}`; `isee_band` is the name of
            the band, or None when the citizen prefers not to say.

        Raises:
            UnauthorizedError: No citizen has this id any more.
            DatabaseConnectionError: The database cannot be read.
        """
        return _profile(self._authenticated_citizen(citizen_id))

    def update_profile(self, citizen_id: int, first_name: object, last_name: object) -> dict:
        """Change the first and last name of a citizen (RF_GCI_13, issue #49).

        The names are checked as in `register` and saved without the spaces around them.
        The e-mail, the ISEE band and the credentials are not changed.

        Args:
            citizen_id: The id of the logged-in citizen.
            first_name: Required, at most 255 characters.
            last_name: Required, at most 255 characters.

        Returns:
            The saved profile, as `get_profile`, and `"message"`.

        Raises:
            UnauthorizedError: No citizen has this id any more.
            InvalidDataError: Missing or too long names, listed in `fields`; nothing is
                saved.
            DataPersistenceError: The database refused the write.
        """
        citizen = self._authenticated_citizen(citizen_id)
        first_name, last_name = _clean(first_name), _clean(last_name)
        invalid = [
            name
            for name, value in (("first_name", first_name), ("last_name", last_name))
            if not value or len(value) > MAX_LENGTH
        ]
        if invalid:
            raise InvalidDataError(fields=invalid)

        citizen.first_name = first_name
        citizen.last_name = last_name
        saved = self.dao.save_citizen(citizen)
        return _profile(saved) | {"message": PROFILE_UPDATED_MESSAGE}

    def update_credentials(
        self,
        citizen_id: int,
        current_password: object,
        new_password: object | None,
        new_email: object | None,
    ) -> dict:
        """Change the e-mail, the password or both of a citizen (RF_GCI_11, issue #49).

        The current password is always required. The new e-mail is saved without the spaces
        around it and in lower case, and the username follows it. The checks run in this
        order, and nothing is changed until they all pass: the formats of every field
        together, the e-mail used by another account, the current password. Citizen and
        credentials are then saved in one transaction.

        Args:
            citizen_id: The id of the logged-in citizen.
            current_password: Required, the password the citizen uses now.
            new_password: None to keep the password; else 8 to 128 characters with a letter
                and a digit.
            new_email: None to keep the e-mail; else a valid e-mail of at most 255 characters
                not used by any other account.

        Returns:
            `{"email", "message"}`, with the saved e-mail.

        Raises:
            UnauthorizedError: No citizen has this id any more.
            InvalidDataError: Invalid fields, listed in `fields`; nothing to change (on
                `new_password` and `new_email`); a wrong current password (on
                `current_password`). Nothing is saved.
            ConflictError: The new e-mail is already registered (`fields == ["new_email"]`).
            DataPersistenceError: The database refused the writes.
        """
        citizen = self._authenticated_citizen(citizen_id)

        invalid = []
        if not isinstance(current_password, str) or current_password == "":
            invalid.append("current_password")
        if new_password is not None and not _is_strong(new_password):
            invalid.append("new_password")
        email = None
        if new_email is not None:
            email = _clean(new_email)
            email = email.lower() if email is not None else None
            if not email or len(email) > MAX_LENGTH or not _EMAIL.fullmatch(email):
                invalid.append("new_email")
        if invalid == ["current_password"]:
            raise InvalidDataError(CURRENT_PASSWORD_MESSAGE, fields=invalid)
        if invalid == ["new_password"]:
            raise InvalidDataError(PASSWORD_MESSAGE, fields=invalid)
        if invalid:
            raise InvalidDataError(fields=invalid)

        email_changed = email is not None and email != citizen.email.lower()
        if new_password is None and not email_changed:
            raise InvalidDataError(NOTHING_TO_CHANGE_MESSAGE, fields=["new_password", "new_email"])

        if email_changed and self._email_used(email):
            raise ConflictError(DUPLICATE_EMAIL_MESSAGE, fields=["new_email"])

        if new_password is not None:
            self.user_controller.change_password(
                citizen.credentials, current_password, new_password
            )
        elif not self.user_controller.check_password(citizen.credentials, current_password):
            raise InvalidDataError(WRONG_PASSWORD_MESSAGE, fields=["current_password"])

        if email_changed:
            citizen.email = email
            self.user_controller.change_username(citizen.credentials, email)
        try:
            saved = self.dao.save_citizen(citizen)
        except DataPersistenceError as error:
            # Another request saved the same e-mail between the check and the write.
            if email_changed and self._email_used(email):
                raise ConflictError(DUPLICATE_EMAIL_MESSAGE, fields=["new_email"]) from error
            raise
        return {"email": saved.email, "message": CREDENTIALS_UPDATED_MESSAGE}

    def _authenticated_citizen(self, citizen_id: int) -> Citizen:
        """Return the logged-in citizen; `UnauthorizedError` when it does not exist any more."""
        citizen = self.dao.get_authenticated_citizen(citizen_id)
        if citizen is None:
            raise UnauthorizedError()
        return citizen

    def count_lot_enrollments(self, lot_ids: list[int]) -> dict[int, dict[str, int]]:
        """Count the active enrollments of each lot by package (UC_GI_1, step 4).

        Args:
            lot_ids: The lots to count.

        Returns:
            `{lot_id: {package name: number of active enrollments}}`, without the lots and
            packages that have none.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        if not lot_ids:
            return {}
        return self.dao.count_lot_enrollments(lot_ids)

    def list_properties(self, citizen_id: int) -> list[dict]:
        """Return the properties of a citizen (RF_GCI_1).

        Args:
            citizen_id: The id of the logged-in citizen.

        Returns:
            One dictionary per property, in the order they were added: `{"id", "address",
            "roof_type", "roof_orientation", "available_area", "contracted_power",
            "annual_consumption", "latitude", "longitude"}`. Data not filled in are None.
        """
        return [_property_data(item) for item in self.dao.list_properties(citizen_id)]

    def add_property(self, citizen_id: int, property_data: dict) -> dict:
        """Add a property of the citizen, with the coordinates of its address (RF_GCI_1).

        Args:
            citizen_id: The id of the logged-in citizen.
            property_data: `{"address", "municipality_id", "roof_type", "roof_orientation",
                "available_area", "contracted_power"}`, checked as in
                `_validated_property_data`.

        Returns:
            The saved property, as one item of `list_properties`.

        Raises:
            InvalidDataError: Invalid fields, a municipality that does not exist (on
                `municipality_id`), or an address the map service does not find ("Indirizzo
                non trovato" on `address`); nothing is saved.
            ExternalServiceError: The map service does not answer; nothing is saved.
            DataPersistenceError: The database refused the write.
        """
        data = _validated_property_data(property_data)
        latitude, longitude = self._coordinates(data)
        item = Property(**data, latitude=latitude, longitude=longitude, citizen_id=citizen_id)
        return _property_data(self.dao.save_property(item))

    def update_property(self, citizen_id: int, property_id: int, property_data: dict) -> dict:
        """Change a property of the citizen (RF_GCI_1).

        The data replace the saved ones: a key that is missing clears that datum. The yearly
        consumption is not changed (issue #16). The address is geocoded again only when it or
        the municipality changes, or when the property has no coordinates yet.

        Args:
            citizen_id: The id of the logged-in citizen.
            property_id: The id of the property.
            property_data: As in `add_property`.

        Returns:
            The saved property, as one item of `list_properties`.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen; nothing is changed.
            InvalidDataError, ExternalServiceError, DataPersistenceError: As in
                `add_property`; nothing is changed.
        """
        item = self._own_property(citizen_id, property_id)
        data = _validated_property_data(property_data)
        moved = (
            data["address"] != item.address
            or data["municipality_id"] != item.municipality_id
            or item.latitude is None
            or item.longitude is None
        )
        if moved:
            item.latitude, item.longitude = self._coordinates(data)
        else:
            self._municipality_name(data["municipality_id"])
        for key, value in data.items():
            setattr(item, key, value)
        return _property_data(self.dao.save_property(item))

    def update_consumption(
        self, citizen_id: int, property_id: int, annual_consumption: object
    ) -> dict:
        """Save the yearly consumption of a property of the citizen (RF_GCI_2).

        Args:
            citizen_id: The id of the logged-in citizen.
            property_id: The id of the property.
            annual_consumption: kWh per year, a number greater than 0 and at most
                `MAX_CONSUMPTION`.

        Returns:
            The data of the property, as `list_properties` gives them, with the new value.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen; nothing changes.
            InvalidDataError: The value is missing, not a number, not greater than 0 or
                greater than `MAX_CONSUMPTION` (`fields == ["annual_consumption"]`).
            DataPersistenceError: The database refused the write.
        """
        item = self._own_property(citizen_id, property_id)
        value = _positive_number(annual_consumption)
        if value is None or value is _INVALID or value > MAX_CONSUMPTION:
            raise InvalidDataError(fields=["annual_consumption"])
        item.annual_consumption = value
        return _property_data(self.dao.save_property(item))

    def calculate_plant(self, citizen_id: int, property_id: int) -> dict:
        """Return the suggested photovoltaic system of a property of the citizen (RF_GCI_7).

        Args:
            citizen_id: The id of the logged-in citizen.
            property_id: The id of the property.

        Returns:
            The result of `PlantCalculationService.calculate_plant`: `{"system_size",
            "annual_yield", "estimated_production", "limited_by", "note"}`.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen.
            InvalidDataError: Data of the property missing or not valid, listed in `fields`.
            ExternalServiceError: PVGIS fails or does not answer in time.
        """
        return self.plant_service.calculate_plant(self._own_property(citizen_id, property_id))

    def _own_property(self, citizen_id: int, property_id: int) -> Property:
        """Return the property, if it belongs to the citizen.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen.
        """
        item = self.dao.get_property(property_id)
        if item is None:
            raise NotFoundError()
        if item.citizen_id != citizen_id:
            raise ForbiddenError()
        return item

    def _municipality_name(self, municipality_id: int) -> str:
        """Return the name of the municipality, or raise `InvalidDataError` on it."""
        municipality = self.region_controller.get_municipality(municipality_id)
        if municipality is None:
            raise InvalidDataError(fields=["municipality_id"])
        return municipality.name

    def _coordinates(self, data: dict) -> tuple[float, float]:
        """Return the latitude and longitude of the address of checked property data."""
        return self.map_service.geocode(
            data["address"], self._municipality_name(data["municipality_id"])
        )

    def remove_property(self, citizen_id: int, property_id: int) -> None:
        """Delete a property of the citizen (RF_GCI_1).

        Args:
            citizen_id: The id of the logged-in citizen.
            property_id: The id of the property.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen; nothing is deleted.
            DataPersistenceError: The database refused the delete, for example because
                energy sheets were generated from the property.
        """
        self._own_property(citizen_id, property_id)
        if not self.dao.delete_property(property_id):
            # Deleted by another request between the read and the delete.
            raise NotFoundError()

    def list_campaigns(self, citizen_id: int) -> list[dict]:
        """Return the open campaigns of the citizen's municipalities (RF_GCI_4).

        The municipalities of a citizen are those of their properties (PMs, 02/12/2026).
        The statuses of the campaigns are brought up to date first (SCD_GCO_1).

        Args:
            citizen_id: The `user_id` of the access token.

        Returns:
            `[{"id", "name", "municipality_id", "municipality", "province", "opening_date",
            "closing_date", "min_enrollments", "enrollment_count", "status", "packages"}]`,
            by closing date and then name; `packages` is `[{"id", "name", "description"}]`
            by id and `enrollment_count` counts the active enrollments. Empty when the
            citizen has no property with a municipality.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        municipality_ids = self.dao.list_municipality_ids(citizen_id)
        if not municipality_ids:
            return []
        self.municipality_controller.update_status()
        campaigns = self.municipality_controller.list_open_campaigns(municipality_ids)
        counts = self._count_enrollments(campaigns)
        return [_describe_campaign(campaign, counts.get(campaign.id, 0)) for campaign in campaigns]

    def get_campaign(self, citizen_id: int, campaign_id: int) -> dict:
        """Return a campaign of the citizen's municipalities (RF_GCI_4).

        Args:
            citizen_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the list.

        Returns:
            The campaign as in `list_campaigns`.

        Raises:
            ForbiddenError: The campaign does not exist, is of a municipality where the
                citizen owns no property, or is scheduled or cancelled.
            DatabaseConnectionError: The database cannot be read.
        """
        campaign = self._visible_campaign(citizen_id, campaign_id)
        if campaign.status not in VISIBLE_STATUSES:
            raise ForbiddenError(CAMPAIGN_NOT_OPEN_MESSAGE)
        counts = self._count_enrollments([campaign])
        return _describe_campaign(campaign, counts.get(campaign.id, 0))

    def join_campaign(
        self, citizen_id: int, campaign_id: object, package_id: object, energy_sheet_id: object
    ) -> dict:
        """Enroll the citizen in an open campaign with a package and an energy sheet (RF_GCI_5).

        The checks run in this order: the ids, the campaign (of the citizen's municipalities,
        then open after its status is brought up to date), the package (admitted by the
        campaign), the energy sheet (of the citizen, of a property in the municipality of the
        campaign, not already used in the campaign). The enrollment is `ACTIVE`, dated today.

        The campaign must also be open by its dates, today between its opening and closing
        dates: `update_status()` logs a failed update and goes on, so the stored status alone
        could still say `OPEN` after the closing date (PR #64 review). The active enrollments
        are counted before the enrollment is saved, so a failed count leaves nothing saved
        (PR #64 review).

        Args:
            citizen_id: The `user_id` of the access token.
            campaign_id: The campaign, a positive integer.
            package_id: The chosen package, a positive integer.
            energy_sheet_id: The energy sheet sent with the enrollment, a positive integer.

        Returns:
            `{"enrollment_id", "enrollment_count", "message"}`; `enrollment_count` counts the
            active enrollments of the campaign, the new one included.

        Raises:
            InvalidDataError: An id is missing or not a positive integer, the package is not
                admitted (`package_id`), or the energy sheet is not the citizen's or is of a
                property in another municipality (`energy_sheet_id`).
            ForbiddenError: The campaign does not exist or is not of the citizen's
                municipalities.
            ConflictError: The campaign is not open, by its status or by its dates, or the
                energy sheet is already used in it (`energy_sheet_id`).
            DatabaseConnectionError: The database cannot be read.
            DataPersistenceError: The database refused the write.
        """
        _check_ids(campaign_id=campaign_id, package_id=package_id, energy_sheet_id=energy_sheet_id)
        campaign = self._visible_campaign(citizen_id, campaign_id)
        today = self.clock()
        if (
            campaign.status is not CampaignStatus.OPEN
            or not campaign.opening_date <= today <= campaign.closing_date
        ):
            raise ConflictError(CAMPAIGN_NOT_OPEN_FOR_ENROLLMENT_MESSAGE)
        if package_id not in {package.id for package in campaign.packages}:
            raise InvalidDataError(PACKAGE_NOT_ADMITTED_MESSAGE, fields=["package_id"])
        sheet = self._energy_sheet(citizen_id, energy_sheet_id)
        if sheet.property.municipality_id != campaign.municipality_id:
            raise InvalidDataError(
                ENERGY_SHEET_OTHER_MUNICIPALITY_MESSAGE, fields=["energy_sheet_id"]
            )
        if self.dao.enrollment_exists(energy_sheet_id, campaign_id):
            raise ConflictError(ALREADY_ENROLLED_MESSAGE, fields=["energy_sheet_id"])

        enrollment_count = self.dao.count_campaign_enrollments([campaign_id]).get(campaign_id, 0)
        enrollment = self.dao.save_enrollment(
            Enrollment(
                enrollment_date=today,
                status=EnrollmentStatus.ACTIVE,
                citizen_id=citizen_id,
                campaign_id=campaign_id,
                package_id=package_id,
                energy_sheet_id=energy_sheet_id,
            )
        )
        return {
            "enrollment_id": enrollment.id,
            "enrollment_count": enrollment_count + 1,
            "message": ENROLLMENT_MESSAGE,
        }

    def list_enrollments(self, citizen_id: int) -> list[dict]:
        """Return the enrollments of the citizen, the latest first (RF_GCI_5).

        Args:
            citizen_id: The `user_id` of the access token.

        Returns:
            `[{"id", "enrollment_date", "status", "campaign_id", "campaign", "package_id",
            "package", "energy_sheet_id"}]`; `campaign` and `package` are names, `status`
            the name of the `EnrollmentStatus`.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return [
            {
                "id": enrollment.id,
                "enrollment_date": enrollment.enrollment_date.isoformat(),
                "status": enrollment.status.name,
                "campaign_id": enrollment.campaign_id,
                "campaign": enrollment.campaign.name,
                "package_id": enrollment.package_id,
                "package": enrollment.package.name,
                "energy_sheet_id": enrollment.energy_sheet_id,
            }
            for enrollment in self.dao.list_enrollments(citizen_id)
        ]

    def list_campaign_enrollments(self, campaign_id: int) -> list[dict]:
        """Return every enrollment of a campaign for its municipality (RF_GCO_4).

        The caller checks that the campaign belongs to the municipality. Names and e-mails
        of the citizens are not returned.

        Args:
            campaign_id: The campaign.

        Returns:
            `[{"enrollment_date", "status", "package", "address", "isee_band"}]`, the latest
            first, of any status: `status` is the name of the `EnrollmentStatus`, `package`
            the name of the package, `address` that of the property of the energy sheet (""
            without an energy sheet), `isee_band` the name of the citizen's `IseeBand` or
            None.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return [
            _describe_campaign_enrollment(enrollment)
            for enrollment in self.dao.list_campaign_enrollments(campaign_id)
        ]

    def list_campaign_member_emails(self, campaign_id: int) -> list[str]:
        """Return the e-mails of the members of a campaign, to notify them (RF_GCO_3).

        The members are the citizens with an active enrollment in the campaign. The caller
        checks that the campaign belongs to the municipality.

        Args:
            campaign_id: The campaign.

        Returns:
            The distinct e-mails, in the order of `list_campaign_enrollments`; empty when
            the campaign has no active enrollment.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return list(
            dict.fromkeys(
                enrollment.citizen.email
                for enrollment in self.dao.list_campaign_enrollments(campaign_id)
                if enrollment.status is EnrollmentStatus.ACTIVE
            )
        )

    def list_campaign_enrollment_details(self, campaign_id: int) -> list[dict]:
        """Return every enrollment of a campaign with what lot management needs (RF_GCO_6).

        The caller checks that the campaign belongs to the municipality. Names, e-mails and
        ISEE bands of the citizens are not returned.

        Args:
            campaign_id: The campaign.

        Returns:
            `[{"id", "enrollment_date", "status", "package_id", "package", "address",
            "lot_id", "latitude", "longitude", "system_size"}]`, in the order of
            `list_campaign_enrollments`, of any status. `address`, `latitude` and
            `longitude` are those of the property of the energy sheet, `system_size` that of
            the sheet; without an energy sheet `address` is "" and the other three are None.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return [
            _describe_lot_enrollment(enrollment)
            for enrollment in self.dao.list_campaign_enrollments(campaign_id)
        ]

    def list_energy_sheets(self, citizen_id: int) -> list[dict]:
        """Return the energy sheets of the citizen, the latest first (RF_GCI_5).

        Args:
            citizen_id: The `user_id` of the access token.

        Returns:
            `[{"id", "generation_date", "system_size", "rec_zone", "property_id", "address",
            "annual_consumption", "municipality_id", "municipality", "province"}]`; the
            municipality fields are None for a property without a municipality.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return [_describe_energy_sheet(sheet) for sheet in self.dao.list_energy_sheets(citizen_id)]

    def _energy_sheet(self, citizen_id: int, energy_sheet_id: int) -> EnergySheet:
        """Return an energy sheet of the citizen.

        Raises:
            InvalidDataError: The citizen has no sheet with this id (`energy_sheet_id`).
            DatabaseConnectionError: The database cannot be read.
        """
        for sheet in self.dao.list_energy_sheets(citizen_id):
            if sheet.id == energy_sheet_id:
                return sheet
        raise InvalidDataError(ENERGY_SHEET_NOT_FOUND_MESSAGE, fields=["energy_sheet_id"])

    def _visible_campaign(self, citizen_id: int, campaign_id: int) -> Campaign:
        """Return a campaign of the citizen's municipalities, with its status up to date.

        Raises:
            ForbiddenError: No such campaign in the citizen's municipalities.
            DatabaseConnectionError: The database cannot be read.
        """
        self.municipality_controller.update_status()
        campaign = self.municipality_controller.get_campaign(campaign_id)
        if campaign is None or campaign.municipality_id not in self.dao.list_municipality_ids(
            citizen_id
        ):
            raise ForbiddenError(CAMPAIGN_NOT_AVAILABLE_MESSAGE)
        return campaign

    def _count_enrollments(self, campaigns: list[Campaign]) -> dict[int, int]:
        """Count the active enrollments of the campaigns."""
        if not campaigns:
            return {}
        return self.dao.count_campaign_enrollments([campaign.id for campaign in campaigns])


def _property_data(item: Property) -> dict:
    """Return the data of a property that its citizen sees."""
    return {
        "id": item.id,
        "address": item.address,
        "municipality_id": item.municipality_id,
        "roof_type": item.roof_type,
        "roof_orientation": item.roof_orientation,
        "available_area": item.available_area,
        "contracted_power": item.contracted_power,
        "annual_consumption": item.annual_consumption,
        "latitude": item.latitude,
        "longitude": item.longitude,
    }


def _validated_property_data(property_data: dict) -> dict:
    """Check the data of a property and return them in the form they are saved (RF_GCI_1).

    `address` and `municipality_id` are required (the municipality is needed to geocode the
    address, PR #59); the other data may be filled in later (`docs/conventions.md` 2.2,
    UC_GCI_15 2.a1), but when given they must be valid. The roof values are compared
    without case, spaces or hyphens, so "A falda" and "Sud Est" are accepted, and saved as
    written in `ROOF_TYPES` and `ROOF_ORIENTATIONS`. Every invalid field is reported at once.

    Args:
        property_data: `{"address", "municipality_id", "roof_type", "roof_orientation",
            "available_area", "contracted_power"}`; missing keys count as not filled in.

    Returns:
        The same keys: `address` without the spaces around it, the roof values in their
        standard spelling, the numbers as `float`, and None for the data not filled in.

    Raises:
        InvalidDataError: Missing or too long address, municipality that is not a whole
            number > 0, roof value outside the lists, or area or power that is not a number
            greater than zero; the fields are in `fields`.
    """
    address = _clean(property_data.get("address"))
    municipality_id = property_data.get("municipality_id")
    data = {
        "address": address,
        "municipality_id": municipality_id,
        "roof_type": _choice(property_data.get("roof_type"), ROOF_TYPES),
        "roof_orientation": _choice(property_data.get("roof_orientation"), ROOF_ORIENTATIONS),
        "available_area": _positive_number(property_data.get("available_area")),
        "contracted_power": _positive_number(property_data.get("contracted_power")),
    }
    invalid = [] if address and len(address) <= MAX_LENGTH else ["address"]
    if not _is_positive_id(municipality_id):
        invalid.append("municipality_id")
    invalid += [
        field
        for field in ("roof_type", "roof_orientation", "available_area", "contracted_power")
        if data[field] is _INVALID
    ]
    if invalid:
        raise InvalidDataError(fields=invalid)
    return data


_INVALID = object()
"""Marks a value that was given but is not valid."""


def _is_positive_id(value: object) -> bool:
    """Tell whether the value is a whole number greater than zero (not a bool or a float)."""
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _choice(value: object, allowed: tuple[str, ...]) -> str | None | object:
    """Return the allowed value that matches, None when not given, or `_INVALID`."""
    if value is None:
        return None
    if isinstance(value, str):
        by_key = {_compact(option): option for option in allowed}
        return by_key.get(_compact(value), _INVALID)
    return _INVALID


def _compact(value: str) -> str:
    """Return the text in lower case, without spaces or hyphens."""
    return "".join(value.lower().replace("-", " ").split())


def _positive_number(value: object) -> float | None | object:
    """Return the value as a float when it is a finite number > 0, None when not given.

    An integer too large for a float, such as 10**400, is invalid too, not a 500 (PR #57
    review).
    """
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        return _INVALID
    try:
        number = float(value)
    except OverflowError:
        return _INVALID
    return number if math.isfinite(number) and number > 0 else _INVALID


def _check_ids(**ids: object) -> None:
    """Check that every id is a positive integer.

    Raises:
        InvalidDataError: The invalid ids in `fields`, with the message of
            `ENROLLMENT_FIELD_MESSAGES` when only one is invalid.
    """
    invalid = [name for name, value in ids.items() if not _is_positive_id(value)]
    if not invalid:
        return
    if len(invalid) == 1:
        raise InvalidDataError(ENROLLMENT_FIELD_MESSAGES[invalid[0]], fields=invalid)
    if invalid == ["package_id", "energy_sheet_id"]:
        raise InvalidDataError(ENROLLMENT_FIELDS_MESSAGE, fields=invalid)
    raise InvalidDataError(fields=invalid)


def _describe_energy_sheet(sheet: EnergySheet) -> dict:
    """Return the fields of an energy sheet shown when joining a campaign."""
    home = sheet.property
    municipality = home.municipality
    return {
        "id": sheet.id,
        "generation_date": sheet.generation_date.isoformat(),
        "system_size": sheet.system_size,
        "rec_zone": sheet.rec_zone,
        "property_id": home.id,
        "address": home.address,
        "annual_consumption": home.annual_consumption,
        "municipality_id": home.municipality_id,
        "municipality": municipality.name if municipality is not None else None,
        "province": municipality.province if municipality is not None else None,
    }


def _describe_campaign_enrollment(enrollment: Enrollment) -> dict:
    """Return the fields of an enrollment shown to the municipality, without personal data."""
    sheet = enrollment.energy_sheet
    band = enrollment.citizen.isee_band
    return {
        "enrollment_date": enrollment.enrollment_date.isoformat(),
        "status": enrollment.status.name,
        "package": enrollment.package.name,
        "address": sheet.property.address if sheet is not None else "",
        "isee_band": band.name if band is not None else None,
    }


def _describe_lot_enrollment(enrollment: Enrollment) -> dict:
    """Return the fields of an enrollment used to form lots, without personal data."""
    sheet = enrollment.energy_sheet
    home = sheet.property if sheet is not None else None
    return {
        "id": enrollment.id,
        "enrollment_date": enrollment.enrollment_date.isoformat(),
        "status": enrollment.status.name,
        "package_id": enrollment.package_id,
        "package": enrollment.package.name,
        "address": home.address if home is not None else "",
        "lot_id": enrollment.lot_id,
        "latitude": home.latitude if home is not None else None,
        "longitude": home.longitude if home is not None else None,
        "system_size": sheet.system_size if sheet is not None else None,
    }


def _describe_campaign(campaign: Campaign, enrollment_count: int) -> dict:
    """Return the fields of a campaign shown to the citizen."""
    return {
        "id": campaign.id,
        "name": campaign.name,
        "municipality_id": campaign.municipality_id,
        "municipality": campaign.municipality.name,
        "province": campaign.municipality.province,
        "opening_date": campaign.opening_date.isoformat(),
        "closing_date": campaign.closing_date.isoformat(),
        "min_enrollments": campaign.min_enrollments,
        "enrollment_count": enrollment_count,
        "status": campaign.status.name,
        "packages": [
            {"id": package.id, "name": package.name, "description": package.description}
            for package in sorted(campaign.packages, key=lambda package: package.id)
        ],
    }


def _profile(citizen: Citizen) -> dict:
    """Return the profile data of a citizen, as `get_profile` (issue #49)."""
    return {
        "first_name": citizen.first_name,
        "last_name": citizen.last_name,
        "email": citizen.email,
        "isee_band": citizen.isee_band.value if citizen.isee_band is not None else None,
    }


def _clean(value: str | None) -> str | None:
    """Return the text without the spaces around it, or None when it is not text."""
    return value.strip() if isinstance(value, str) else None


def _is_strong(password: str | None) -> bool:
    """Tell whether the password has 8 to 128 characters, a letter and a digit."""
    return (
        isinstance(password, str)
        and PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH
        and _LETTER.search(password) is not None
        and _DIGIT.search(password) is not None
    )


def _isee_band(value: str | None) -> IseeBand | None:
    """Turn the name of a band into the `IseeBand`; None stays None."""
    if value is None:
        return None
    if isinstance(value, str) and value in IseeBand.__members__:
        return IseeBand[value]
    raise InvalidDataError(fields=["isee_band"])
