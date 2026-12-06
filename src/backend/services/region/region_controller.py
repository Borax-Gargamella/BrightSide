"""Facade of the Region Management subsystem (SDD 3.2.2)."""

import re

from dao.region_dao import RegionDAO
from dao.region_dao_interface import RegionDAOInterface
from dao.user_dao import UserDAO
from errors import ConflictError, DataPersistenceError, ForbiddenError, InvalidDataError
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
"""What the region sees of each of its municipalities: no credentials (issue #37); the list
adds `active` (issue #74)."""

PROVINCES = ("AV", "BN", "CE", "NA", "SA")
"""Codes of the provinces of Campania, the only region of the platform (issue #37)."""

MUNICIPALITY_REGISTERED_MESSAGE = "Comune registrato con successo"
"""Message shown with the credentials of the new municipality (issue #37)."""

MUNICIPALITY_UPDATED_MESSAGE = "Comune aggiornato con successo"
"""Message shown after the region changed the profile of a municipality (issue #74)."""

NEW_MUNICIPALITY_CREDENTIALS_MESSAGE = "Nuove credenziali generate"
"""Message shown with the new password of a municipality (issue #74)."""

MUNICIPALITY_DISABLED_MESSAGE = "Comune disabilitato"
"""Message shown after the region disabled a municipality (issue #74)."""

MUNICIPALITY_ENABLED_MESSAGE = "Comune riabilitato"
"""Message shown after the region enabled a municipality again (issue #74)."""

MUNICIPALITY_NOT_AVAILABLE_MESSAGE = "Comune non disponibile per la tua Regione"
"""The municipality does not exist or another region registered it (issue #74, RAD wording
TODO)."""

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
        name, province, email = _clean_municipality(name, province, email)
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

    def update_municipality(
        self,
        region_id: int,
        municipality_id: int,
        name: object,
        province: object,
        email: object,
    ) -> dict:
        """Change the profile of a municipality of the region (RF_GR_1, RF_GU_3, issue #74).

        The fields are cleaned and checked as in `create_municipality`; the municipality's
        own name and province, and its own PEC, are not a conflict. The PEC is the username
        of the municipality: when it changes, the username changes with it, through
        `UserController.change_username`, and the municipality logs in with the new PEC
        only. Municipality and credentials are saved in one transaction; the password does
        not change.

        Args:
            region_id: The `user_id` of the token of the region.
            municipality_id: The id of the municipality to change.
            name: The new name; at most 255 characters.
            province: The two-letter code of its province, one of `PROVINCES`.
            email: The new PEC, which becomes the username; at most 255 characters.

        Returns:
            `{"id", "name", "province", "email", "message"}`.

        Raises:
            ForbiddenError: The municipality does not exist or belongs to another region;
                checked before the fields.
            InvalidDataError: Missing or invalid fields, listed in `fields`.
            ConflictError: Another municipality has the same name and province
                (`fields == ["name", "province"]`), or the new PEC is already the username of
                another account (`fields == ["email"]`).
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the writes.
        """
        municipality = self._region_municipality(region_id, municipality_id)
        name, province, email = _clean_municipality(name, province, email)
        _validate_municipality(name, province, email)
        place_changed = not (
            name.lower() == municipality.name.lower() and province == municipality.province
        )
        email_changed = email != municipality.email.lower()
        self._check_duplicates(
            name, province, email, check_place=place_changed, check_email=email_changed
        )

        municipality.name = name
        municipality.province = province
        municipality.email = email
        if email_changed:
            self.user_controller.change_username(municipality.credentials, email)
        try:
            saved = self.dao.update_municipality(municipality)
        except DataPersistenceError as error:
            # Another request saved the same PEC between the checks and the write.
            try:
                self._check_duplicates(
                    name, province, email, check_place=place_changed, check_email=email_changed
                )
            except ConflictError as conflict:
                raise conflict from error
            raise
        return {
            "id": saved.id,
            "name": saved.name,
            "province": saved.province,
            "email": saved.email,
            "message": MUNICIPALITY_UPDATED_MESSAGE,
        }

    def regenerate_municipality_credentials(self, region_id: int, municipality_id: int) -> dict:
        """Give a municipality of the region a new generated password (RF_GR_2, RF_GU_2).

        The new password is saved only as its salted hash by `UserController.reset_password`,
        and returned once in clear text so that the region can send it; it is never stored or
        logged. The old password stops working; the username, the PEC, does not change.

        Args:
            region_id: The `user_id` of the token of the region.
            municipality_id: The id of the municipality.

        Returns:
            `{"municipality_id", "username", "password", "message"}`.

        Raises:
            ForbiddenError: The municipality does not exist or belongs to another region.
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """
        municipality = self._region_municipality(region_id, municipality_id)
        municipality_id, username = municipality.id, municipality.email
        password = self.user_controller.reset_password(municipality.credentials_id)
        return {
            "municipality_id": municipality_id,
            "username": username,
            "password": password,
            "message": NEW_MUNICIPALITY_CREDENTIALS_MESSAGE,
        }

    def disable_municipality(self, region_id: int, municipality_id: int) -> dict:
        """Disable the account of a municipality of the region (RF_GR_3, issue #74).

        The municipality can no longer log in ("Account disabilitato"); its campaigns, lots
        and enrollments do not change, and installers still see its open campaigns. Tokens
        already issued stay valid until they expire (`docs/conventions.md` section 3.4).
        Disabling a municipality that is already disabled is not an error.

        Args:
            region_id: The `user_id` of the token of the region.
            municipality_id: The id of the municipality.

        Returns:
            `{"id", "active", "message"}`, with `active` False.

        Raises:
            ForbiddenError: The municipality does not exist or belongs to another region.
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """
        return self._set_municipality_active(
            region_id, municipality_id, False, MUNICIPALITY_DISABLED_MESSAGE
        )

    def enable_municipality(self, region_id: int, municipality_id: int) -> dict:
        """Enable again the account of a municipality of the region (RF_GR_3, issue #74).

        The municipality logs in again with its current credentials. Enabling a municipality
        that is already enabled is not an error.

        Args:
            region_id: The `user_id` of the token of the region.
            municipality_id: The id of the municipality.

        Returns:
            `{"id", "active", "message"}`, with `active` True.

        Raises:
            ForbiddenError: The municipality does not exist or belongs to another region.
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """
        return self._set_municipality_active(
            region_id, municipality_id, True, MUNICIPALITY_ENABLED_MESSAGE
        )

    def list_region_municipalities(self, region_id: int) -> list[dict]:
        """Return the municipalities registered by the region, by name (issues #37, #74).

        Args:
            region_id: The `user_id` of the token of the region.

        Returns:
            `[{"id", "name", "province", "email", "active"}]`; `active` is False when the
            region disabled the municipality. No other field of the credentials.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """
        return [
            {
                **{key: getattr(municipality, key) for key in REGION_MUNICIPALITY_KEYS},
                "active": municipality.credentials.active,
            }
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

    def _region_municipality(self, region_id: int, municipality_id: int) -> Municipality:
        """Return a municipality of the region (issue #74).

        Raises:
            ForbiddenError: No municipality has this id, or another region registered it.
        """
        municipality = self.dao.get_authenticated_municipality(municipality_id)
        if municipality is None or municipality.region_id != region_id:
            raise ForbiddenError(MUNICIPALITY_NOT_AVAILABLE_MESSAGE)
        return municipality

    def _set_municipality_active(
        self, region_id: int, municipality_id: int, active: bool, message: str
    ) -> dict:
        """Set the `active` flag of a municipality of the region (issue #74).

        Raises:
            ForbiddenError: No municipality has this id, or another region registered it.
        """
        municipality = self._region_municipality(region_id, municipality_id)
        municipality_id, credentials_id = municipality.id, municipality.credentials_id
        self.user_controller.set_active(credentials_id, active)
        return {"id": municipality_id, "active": active, "message": message}

    def _check_duplicates(
        self,
        name: str,
        province: str,
        email: str,
        *,
        check_place: bool = True,
        check_email: bool = True,
    ) -> None:
        """Raise a `ConflictError` if the municipality or its PEC is already registered.

        Args:
            name: The name of the municipality.
            province: The code of its province.
            email: Its PEC.
            check_place: Whether to check name and province; False when they are those of the
                municipality being changed (issue #74).
            check_email: Whether to check the PEC; False when it is the one of the
                municipality being changed (issue #74).
        """
        if check_place and self.dao.municipality_exists(name, province):
            raise ConflictError(DUPLICATE_MUNICIPALITY_MESSAGE, fields=["name", "province"])
        if check_email and self.user_controller.username_exists(email):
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


def _clean_municipality(name: object, province: object, email: object) -> tuple:
    """Return the fields cleaned as `create_municipality` saves them (issue #74).

    Texts lose the spaces around them, the province goes to upper case and the PEC to lower
    case; values that are not texts stay as they are, for `_validate_municipality`.
    """
    name = _clean(name)
    province = _clean(province)
    if isinstance(province, str):
        province = province.upper()
    email = _clean(email)
    if isinstance(email, str):
        email = email.lower()
    return name, province, email


def _clean(value: object) -> object:
    """Return a text without the spaces around it; any other value as it is."""
    return value.strip() if isinstance(value, str) else value
