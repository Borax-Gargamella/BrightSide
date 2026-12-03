"""Facade of the Region Management subsystem (SDD 3.2.2)."""

from dao.region_dao import RegionDAO
from dao.region_dao_interface import RegionDAOInterface
from dao.user_dao import UserDAO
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


class RegionController:
    """Entry point of the Region Management subsystem for the endpoints and other subsystems.

    Attributes:
        dao: Persistence interface of the Region Management subsystem.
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
        self.registration_service = InstallerRegistrationService(
            dao, user_controller or UserController(UserDAO())
        )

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


def _installer(installer: Installer) -> dict:
    """Return what the list shows of an installer."""
    return {key: getattr(installer, key) for key in INSTALLER_KEYS}
