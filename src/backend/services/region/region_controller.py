"""Facade of the Region Management subsystem (SDD 3.2.2)."""

from dao.region_dao_interface import RegionDAOInterface
from models.municipality import Municipality


class RegionController:
    """Entry point of the Region Management subsystem for the other subsystems.

    Attributes:
        dao: Persistence interface of the Region Management subsystem.
    """

    def __init__(self, dao: RegionDAOInterface) -> None:
        """Create the controller.

        Args:
            dao: Where the municipalities and installers are saved.
        """
        self.dao = dao

    def get_authenticated_municipality(self, municipality_id: int) -> Municipality | None:
        """Return the municipality of the logged-in user, or None (SD_GCO_1, step 5).

        Args:
            municipality_id: The `user_id` of the access token (`flask.g.user`).
        """
        return self.dao.get_authenticated_municipality(municipality_id)
