"""Persistence interface of the Region Management subsystem (GR)."""

from abc import ABC, abstractmethod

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
