"""Facade of the Region Management subsystem (SDD 3.2.2)."""

import re

from dao.region_dao import RegionDAO
from dao.region_dao_interface import RegionDAOInterface
from dao.user_dao import UserDAO
from errors import ConflictError, DataPersistenceError, InvalidDataError
from models.credentials import Role
from models.installer import Installer
from models.municipality import Municipality
from services.region.installer_registration_service import InstallerRegistrationService
from services.user.user_controller import UserController

INSTALLER_KEYS = (
    "id",
    "company_name",
    "vat_number",
    "certified_email",
    "contact_person",
    "operating_area",
)
"""What the list of the installers shows of each one: no credentials (issue #35)."""

MUNICIPALITY_KEYS = ("id", "name", "province")
"""What a citizen sees of a municipality when choosing it for a property (issue #15)."""

REGION_MUNICIPALITY_KEYS = ("id", "name", "province", "email")
"""What the region sees of each of its municipalities: no credentials (issue #37)."""

PROVINCES = ("AV", "BN", "CE", "NA", "SA")
"""Codes of the provinces of Campania, the only region of the platform (issue #37)."""

MUNICIPALITY_REGISTERED_MESSAGE = "Comune registrato con successo"
"""Message shown with the credentials of the new municipality (issue #37)."""

DUPLICATE_MUNICIPALITY_MESSAGE = "Comune già registrato nel sistema"
"""A municipality with the same name and province is already registered."""

DUPLICATE_MUNICIPALITY_EMAIL_MESSAGE = "PEC già registrata nel sistema"
"""The PEC of the municipality is already the username of another account."""

INVALID_MUNICIPALITY_FIELDS_MESSAGE = (
    "Compilare tutti i campi obbligatori: nome del Comune, provincia e PEC con «@» e dominio."
)
"""Message when more than one field is missing or invalid."""

MUNICIPALITY_NAME_MISSING_MESSAGE = "Inserire il nome del Comune"
MUNICIPALITY_NAME_TOO_LONG_MESSAGE = "Il nome del Comune può avere al massimo 255 caratteri"
PROVINCE_MISSING_MESSAGE = "Selezionare la provincia"
MUNICIPALITY_EMAIL_MISSING_MESSAGE = "Inserire la PEC del Comune"
MUNICIPALITY_EMAIL_FORMAT_MESSAGE = "Inserire una PEC valida, con «@» e dominio"
MUNICIPALITY_EMAIL_TOO_LONG_MESSAGE = "La PEC del Comune può avere al massimo 255 caratteri"

MAX_LENGTH = 255
"""Longest text the `Municipality` columns accept (`String(255)`)."""

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class RegionController:
    """Entry point of the Region Management subsystem for the endpoints and other subsystems.

    Attributes:
        dao: Persistence interface of the Region Management subsystem.
        user_controller: Builds the credentials (SDD 3.2.2: `UserController` owns them).
        registration_service: Registers the installers (UC_GR_4).
    """

    def __init__(
        self, dao: RegionDAOInterface, user_controller: UserController | None = None
    ) -> None:
        """Create the controller.

        Args:
            dao: Where the municipalities and installers are saved.
            user_controller: The `UserController` that owns the credentials (SDD 3.2.2); one
                on the database of the request when None.
        """
        self.dao = dao
        self.user_controller = user_controller or UserController(UserDAO())
        self.registration_service = InstallerRegistrationService(dao, self.user_controller)

    @classmethod
    def default(cls) -> "RegionController":
        """Return a controller on the database of the request."""
        return cls(RegionDAO(), UserController(UserDAO()))

    def get_authenticated_municipality(self, municipality_id: int) -> Municipality | None:
        """Return the municipality of the logged-in user, or None (SD_GCO_1, step 5).

        Args:
            municipality_id: The `user_id` of the access token (`flask.g.user`).
        """
        return self.dao.get_authenticated_municipality(municipality_id)

    def get_municipality(self, municipality_id: int) -> Municipality | None:
        """Return the municipality with this id, or None (issue #15).

        The citizens' properties use it: the map service needs the name of the municipality.

        Args:
            municipality_id: The id of the municipality.
        """
        return self.dao.get_authenticated_municipality(municipality_id)

    def list_municipalities(self) -> list[dict]:
        """Return every municipality, by name, for the "Comune" list of a property (issue #15).

        Returns:
            `[{"id", "name", "province"}]`; no e-mail or credentials.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """
        return [
            {key: getattr(municipality, key) for key in MUNICIPALITY_KEYS}
            for municipality in self.dao.list_municipalities()
        ]

    def create_municipality(
        self, name: object, province: object, email: object, region_id: int
    ) -> dict:
        """Register a municipality of the region and generate its credentials (RF_GR_5).

        The texts are saved without the spaces around them, the province in upper case and
        the PEC in lower case: it is the username of the municipality. The password is
        generated, saved only as its salted hash, and returned once in clear text, so that
        the region can send it to the PEC of the municipality; it is never stored or logged.
        The credentials and the municipality are saved in one transaction, so a failure
        leaves no row behind.

        Args:
            name: The name of the municipality, e.g. "Cicciano"; at most 255 characters.
            province: The two-letter code of its province, one of `PROVINCES`.
            email: The PEC of the municipality, which becomes its username; at most 255
                characters.
            region_id: The `user_id` of the token of the region.

        Returns:
            `{"municipality_id", "username", "password", "message"}`.

        Raises:
            InvalidDataError: Missing or invalid fields, listed in `fields`; when only one is
                invalid, the message says what is wrong with it.
            ConflictError: A municipality with the same name and province is already
                registered (`fields == ["name", "province"]`), or the PEC is already the
                username of another account (`fields == ["email"]`).
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the writes.
        """
        name = _clean(name)
        province = _clean(province)
        if isinstance(province, str):
            province = province.upper()
        email = _clean(email)
        if isinstance(email, str):
            email = email.lower()
        _validate_municipality(name, province, email)
        self._check_duplicates(name, province, email)

        credentials, password = self.user_controller.new_credentials(email, Role.MUNICIPALITY)
        municipality = Municipality(
            name=name,
            province=province,
            email=email,
            region_id=region_id,
            credentials=credentials,
        )
        try:
            saved = self.dao.save_municipality(municipality)
        except DataPersistenceError as error:
            # Another request saved the same PEC between the checks and the write: the
            # username is unique in the database, so the write fails and the check gives the
            # 409. The same name and province is not unique in the database: two identical
            # requests at the same instant can both be saved (known limit, conventions 1.1).
            try:
                self._check_duplicates(name, province, email)
            except ConflictError as conflict:
                raise conflict from error
            raise
        return {
            "municipality_id": saved.id,
            "username": credentials.username,
            "password": password,
            "message": MUNICIPALITY_REGISTERED_MESSAGE,
        }

    def list_region_municipalities(self, region_id: int) -> list[dict]:
        """Return the municipalities registered by the region, by name (issue #37).

        Args:
            region_id: The `user_id` of the token of the region.

        Returns:
            `[{"id", "name", "province", "email"}]`; no credentials.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """
        return [
            {key: getattr(municipality, key) for key in REGION_MUNICIPALITY_KEYS}
            for municipality in self.dao.list_municipalities(region_id)
        ]

    def register_installer(self, installer_data: dict, region_id: int) -> dict:
        """Register an installer of the region and generate its credentials (UC_GR_4).

        Args:
            installer_data: The fields of the form (see `InstallerRegistrationService`).
            region_id: The `user_id` of the token of the region.

        Returns:
            `{"installer_id", "username", "password", "message"}`; the password is in clear
            text, only in this result.

        Raises:
            InvalidDataError, ConflictError, DatabaseConnectionError, DataPersistenceError: As
                `InstallerRegistrationService.register_installer`.
        """
        return self.registration_service.register_installer(installer_data, region_id)

    def list_installers(self, region_id: int) -> list[dict]:
        """Return the installers registered by the region, by company name.

        Args:
            region_id: The `user_id` of the token of the region.

        Returns:
            `[{"id", "company_name", "vat_number", "certified_email", "contact_person",
            "operating_area"}]`.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """
        return [_installer(installer) for installer in self.dao.list_installers(region_id)]

    def get_installer(self, installer_id: int) -> Installer | None:
        """Return an installer with its operating area, or None (UC_GI_1, step 2).

        Args:
            installer_id: The `user_id` of the installer's token.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.get_installer(installer_id)

    def _check_duplicates(self, name: str, province: str, email: str) -> None:
        """Raise a `ConflictError` if the municipality or its PEC is already registered."""
        if self.dao.municipality_exists(name, province):
            raise ConflictError(DUPLICATE_MUNICIPALITY_MESSAGE, fields=["name", "province"])
        if self.user_controller.username_exists(email):
            raise ConflictError(DUPLICATE_MUNICIPALITY_EMAIL_MESSAGE, fields=["email"])


def _installer(installer: Installer) -> dict:
    """Return what the list shows of an installer."""
    return {key: getattr(installer, key) for key in INSTALLER_KEYS}


def _validate_municipality(name: object, province: object, email: object) -> None:
    """Check the fields of a new municipality; the invalid ones are reported together.

    Raises:
        InvalidDataError: Missing or invalid fields, in the order of the form.
    """
    problems = {
        field: message
        for field, message in (
            ("name", _name_problem(name)),
            ("province", _province_problem(province)),
            ("email", _email_problem(email)),
        )
        if message is not None
    }
    if len(problems) == 1:
        ((field, message),) = problems.items()
        raise InvalidDataError(message, fields=[field])
    if problems:
        raise InvalidDataError(INVALID_MUNICIPALITY_FIELDS_MESSAGE, fields=list(problems))


def _name_problem(name: object) -> str | None:
    """Return the message for an invalid name, or None when it is valid."""
    if not isinstance(name, str) or not name:
        return MUNICIPALITY_NAME_MISSING_MESSAGE
    if len(name) > MAX_LENGTH:
        return MUNICIPALITY_NAME_TOO_LONG_MESSAGE
    return None


def _province_problem(province: object) -> str | None:
    """Return the message for a province that is not one of `PROVINCES`, or None."""
    if province not in PROVINCES:
        return PROVINCE_MISSING_MESSAGE
    return None


def _email_problem(email: object) -> str | None:
    """Return the message for an invalid PEC, or None when it is valid."""
    if not isinstance(email, str) or not email:
        return MUNICIPALITY_EMAIL_MISSING_MESSAGE
    if len(email) > MAX_LENGTH:
        return MUNICIPALITY_EMAIL_TOO_LONG_MESSAGE
    if not _EMAIL.fullmatch(email):
        return MUNICIPALITY_EMAIL_FORMAT_MESSAGE
    return None


def _clean(value: object) -> object:
    """Return a text without the spaces around it; any other value as it is."""
    return value.strip() if isinstance(value, str) else value
