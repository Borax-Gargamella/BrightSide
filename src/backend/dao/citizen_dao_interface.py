"""Persistence interface of the Citizen Management subsystem (GCI)."""

from abc import ABC, abstractmethod

from models.citizen import Citizen, IseeBand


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
    def create_citizen(self, citizen_data: dict, credentials_id: int) -> Citizen:
        """Save a new citizen linked to its credentials (RF_GCI_12).

        Args:
            citizen_data: `{"first_name", "last_name", "email", "isee_band"}`; `isee_band`
                is an `IseeBand` or None.
            credentials_id: The id of the citizen's credentials.

        Returns:
            The saved citizen, with its id.

        Raises:
            DataPersistenceError: The database refused the write.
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
