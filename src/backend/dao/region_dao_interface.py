"""Persistence interface of the Region Management subsystem (GR)."""

from abc import ABC, abstractmethod

from models.installer import Installer
from models.municipality import Municipality


class RegionDAOInterface(ABC):
    """Operations of `RegionController` on its entities.

    Entities (SDD 3.2.2): `Municipality`, `Installer`.
    Each feature issue adds its methods here and in `RegionDAO`.
    """

    @abstractmethod
    def get_authenticated_municipality(self, municipality_id: int) -> Municipality | None:
        """Return the municipality of the logged-in user (SD_GCO_1, step 5).

        Args:
            municipality_id: The `user_id` of the access token.

        Returns:
            The municipality, or None when it does not exist any more.
        """

    @abstractmethod
    def list_municipalities(self, region_id: int | None = None) -> list[Municipality]:
        """Return the municipalities, by name.

        Without a region it returns every municipality (issue #15: the "Comune" list of a
        property); with a region only the municipalities it registered (issue #37).

        Args:
            region_id: The id of the region, the `user_id` of its token; None for all.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """

    @abstractmethod
    def municipality_exists(self, name: str, province: str) -> bool:
        """Tell whether a municipality with this name and province is already registered.

        The name is compared ignoring case, across every region (issue #37).

        Args:
            name: The name of the municipality, e.g. "Cicciano".
            province: The two-letter code of its province, e.g. "NA".

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """

    @abstractmethod
    def save_municipality(self, municipality: Municipality) -> Municipality:
        """Save a new municipality together with its new credentials, in one transaction.

        Either both rows are saved or none is, so that no credentials are left without a
        municipality (issue #37).

        Args:
            municipality: The municipality to save, with `region_id` and its unsaved
                `credentials`.

        Returns:
            The saved municipality, with its id.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the writes, for example because the
                username is already used.
        """

    @abstractmethod
    def update_municipality(self, municipality: Municipality) -> Municipality:
        """Save the changes of a municipality and of its credentials, in one transaction.

        Either both rows are changed or none is, so that the username always follows the PEC
        (issue #74).

        Args:
            municipality: A municipality read with `get_authenticated_municipality`, with its
                changes.

        Returns:
            The saved municipality.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the writes, for example because the
                username is already used.
        """

    @abstractmethod
    def vat_number_exists(self, vat_number: str) -> bool:
        """Tell whether an installer with this VAT number is already registered (UC_GR_4, step 4).

        Args:
            vat_number: The VAT number, 11 digits.

        Raises:
            DatabaseConnectionError: The database cannot be reached (UC_GR_4, flow 4.c1).
        """

    @abstractmethod
    def save_installer(self, installer: Installer) -> Installer:
        """Save a new installer together with its new credentials, in one transaction.

        Either both rows are saved or none is, so that no credentials are left without an
        installer (UC_GR_4, exit condition on failure).

        Args:
            installer: The installer to save, with `region_id` and its unsaved `credentials`.

        Returns:
            The saved installer, with its id.

        Raises:
            DatabaseConnectionError: The database cannot be reached (UC_GR_4, flow 4.c1).
            DataPersistenceError: The database refused the writes, for example because the
                VAT number or the username is already used.
        """

    @abstractmethod
    def list_installers(self, region_id: int) -> list[Installer]:
        """Return the installers registered by a region, by company name.

        Args:
            region_id: The id of the region, the `user_id` of its token.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """

    @abstractmethod
    def get_installer(self, installer_id: int) -> Installer | None:
        """Return an installer, with its operating area (UC_GI_1, step 2).

        Args:
            installer_id: The id of the installer, the `user_id` of its token.

        Returns:
            The installer, or None when it does not exist.

        Raises:
            DatabaseConnectionError: The database cannot be read (UC_GI_1, flow 2.b1).
        """
