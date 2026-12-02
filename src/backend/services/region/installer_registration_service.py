"""Registration of an installer and generation of its credentials (UC_GR_4)."""

from dao.region_dao_interface import RegionDAOInterface
from errors import ConflictError, DataPersistenceError, InvalidDataError
from models.credentials import Role
from models.installer import Installer
from services.region.installer_data_validator import (
    DUPLICATE_VAT_NUMBER_MESSAGE,
    FIELDS,
    InstallerDataValidator,
)
from services.user.user_controller import UserController

REGISTERED_MESSAGE = "Azienda registrata con successo"
"""Message of step 5 of UC_GR_4."""

DUPLICATE_CERTIFIED_EMAIL_MESSAGE = "PEC aziendale già registrata nel sistema"
"""A PEC already used as the username of another account (issue #35, not in the RAD)."""


class InstallerRegistrationService:
    """Coordinates UC_GR_4: checks the data, generates the credentials, saves the installer.

    Attributes:
        dao: Persistence interface of the Region Management subsystem.
        validator: Checks the data of the form.
        user_controller: Creates the credentials (SDD 3.2.2: `UserController` owns them).
    """

    def __init__(self, dao: RegionDAOInterface, user_controller: UserController) -> None:
        """Create the service.

        Args:
            dao: Where the installers are saved.
            user_controller: The `UserController` that builds the credentials.
        """
        self.dao = dao
        self.validator = InstallerDataValidator(dao)
        self.user_controller = user_controller

    def register_installer(self, installer_data: dict, region_id: int) -> dict:
        """Register an installer of the region and generate its credentials (steps 4 and 5).

        Texts are saved without the spaces around them, the PEC in lower case: it is the
        username of the installer. The password is generated, saved only as its salted hash,
        and returned once in clear text, so that the region can send it by PEC (step 6); it
        is never stored or logged. The credentials and the installer are saved in one
        transaction, so a failure leaves no row behind.

        Args:
            installer_data: `company_name`, `vat_number`, `certified_email`,
                `contact_person` and `operating_area` (the name of the region or of one of
                its provinces). Other keys are ignored.
            region_id: The `user_id` of the token of the region.

        Returns:
            `{"installer_id", "username", "password", "message"}`.

        Raises:
            InvalidDataError: Missing or invalid fields (flow 4.b2), or a VAT number already
                registered (flow 4.a2); the fields are in `fields`.
            ConflictError: The PEC is already the username of another account
                (`fields == ["certified_email"]`).
            DatabaseConnectionError: The database cannot be reached (flow 4.c1).
            DataPersistenceError: The database refused the writes.
        """
        data = {field: _clean(installer_data.get(field)) for field in FIELDS}
        if isinstance(data["certified_email"], str):
            data["certified_email"] = data["certified_email"].lower()
        self.validator.validate_installer_data(data)
        self.validator.check_vat_number(data["vat_number"])
        if self.user_controller.username_exists(data["certified_email"]):
            raise ConflictError(DUPLICATE_CERTIFIED_EMAIL_MESSAGE, fields=["certified_email"])

        credentials, password = self.user_controller.new_credentials(
            data["certified_email"], Role.INSTALLER
        )
        installer = Installer(**data, region_id=region_id, credentials=credentials)
        try:
            saved = self.dao.save_installer(installer)
        except DataPersistenceError as error:
            # Another request saved the same VAT number or PEC between the checks and the
            # write: the database refused the duplicate.
            self._report_duplicate(data, error)
            raise
        return {
            "installer_id": saved.id,
            "username": credentials.username,
            "password": password,
            "message": REGISTERED_MESSAGE,
        }

    def _report_duplicate(self, data: dict, error: DataPersistenceError) -> None:
        """Raise the error of a duplicate refused by the database, if that is what happened."""
        if self.dao.vat_number_exists(data["vat_number"]):
            raise InvalidDataError(DUPLICATE_VAT_NUMBER_MESSAGE, fields=["vat_number"]) from error
        if self.user_controller.username_exists(data["certified_email"]):
            raise ConflictError(
                DUPLICATE_CERTIFIED_EMAIL_MESSAGE, fields=["certified_email"]
            ) from error


def _clean(value: object) -> object:
    """Return a text without the spaces around it; any other value as it is."""
    return value.strip() if isinstance(value, str) else value
