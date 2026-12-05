"""Persistence interface of the Admin Management subsystem (GA)."""

from abc import ABC, abstractmethod

from models.region import Region


class AdminDAOInterface(ABC):
    """Operations of `AdminController` on its entities.

    Entities (SDD 3.2.2): `Region`.
    Each feature issue adds its methods here and in `AdminDAO`.
    """

    @abstractmethod
    def region_email_exists(self, email: str) -> bool:
        """Tell whether a region with this e-mail is already registered, ignoring case (RF_GA_1).

        Args:
            email: The e-mail of the region.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """

    @abstractmethod
    def save_region(self, region: Region) -> Region:
        """Save a new region together with its new credentials, in one transaction.

        Either both rows are saved or none is, so that no credentials are left without a
        region (issue #36).

        Args:
            region: The region to save, with its unsaved `credentials`.

        Returns:
            The saved region, with its id.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the writes, for example because the
                username is already used.
        """

    @abstractmethod
    def list_regions(self) -> list[Region]:
        """Return every region, by name (ignoring case), then by id.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """
