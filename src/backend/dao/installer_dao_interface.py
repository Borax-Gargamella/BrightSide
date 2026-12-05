"""Persistence interface of the Installer Management subsystem (GI)."""

from abc import ABC, abstractmethod

from models.offer import Offer


class InstallerDAOInterface(ABC):
    """Operations of `InstallerController` on its entities.

    Entities (SDD 3.2.2): `Offer`.
    Each feature issue adds its methods here and in `InstallerDAO`.
    """

    @abstractmethod
    def get_offer(self, installer_id: int, lot_id: int) -> Offer | None:
        """Return the offer of the installer for the lot, in any status, or None (UC_GI_2).

        There is at most one: `Offer` is unique by lot and installer (2.2).

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def count_offers(self, lot_id: int) -> int:
        """Return how many offers a lot has received, of any status (RF_GCO_6).

        Withdrawn offers count too: a lot that has received an offer can no longer be
        changed by its municipality.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def save_offer(self, offer: Offer) -> Offer:
        """Save a new offer, or the changes of one read with `get_offer` (UC_GI_2, step 7).

        Returns:
            The saved offer, with its id.

        Raises:
            DataPersistenceError: The database refused the write; nothing is saved.
        """
