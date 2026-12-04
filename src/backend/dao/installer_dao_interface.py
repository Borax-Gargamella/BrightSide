"""Persistence interface of the Installer Management subsystem (GI)."""

from abc import ABC, abstractmethod


class InstallerDAOInterface(ABC):
    """Operations of `InstallerController` on its entities.

    Entities (SDD 3.2.2): `Offer`.
    Each feature issue adds its methods here and in `InstallerDAO`.
    """

    @abstractmethod
    def count_offers(self, lot_id: int) -> int:
        """Return how many offers a lot has received, of any status (RF_GCO_6).

        Withdrawn offers count too: a lot that has received an offer can no longer be
        changed by its municipality.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
