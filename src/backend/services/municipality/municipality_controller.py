"""Facade of the Municipality Management subsystem.

Campaign creation (RF_GCO_1), the campaigns of a municipality and their enrollments
(RF_GCO_4).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from dao.citizen_dao import CitizenDAO
from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import MunicipalityDAOInterface
from dao.region_dao import RegionDAO
from dao.user_dao import UserDAO
from errors import DataPersistenceError, ForbiddenError
from models.campaign import Campaign
from models.lot import Lot
from services.municipality.campaign_creation_service import CampaignCreationService
from services.municipality.campaign_status_manager import CampaignStatusManager
from services.municipality.clock import Clock, today_in_rome
from services.region.region_controller import RegionController
from services.user.user_controller import UserController

if TYPE_CHECKING:
    from services.citizen.citizen_controller import CitizenController

CREATED_MESSAGE = "Campagna creata con successo"
"""Message of step 5 of UC_GCO_1."""

CAMPAIGN_NOT_OWNED_MESSAGE = "Campagna non disponibile per il tuo Comune"
"""A campaign that does not exist or belongs to another municipality (issue #40)."""

logger = logging.getLogger(__name__)


class MunicipalityController:
    """Entry point of the Municipality Management subsystem for the endpoints.

    Attributes:
        dao: Persistence interface of the Municipality Management subsystem.
        creation_service: Creates the campaigns (UC_GCO_1).
        status_manager: Applies the time transitions of the campaigns (SCD_GCO_1).
        citizen_controller: Reads the enrollments, which belong to Citizen Management
            (SDD 3.2.2); built on first use when not given.
    """

    def __init__(
        self,
        dao: MunicipalityDAOInterface,
        region_controller: RegionController,
        clock: Clock = today_in_rome,
        citizen_controller: CitizenController | None = None,
    ) -> None:
        """Create the controller.

        Args:
            dao: Where the campaigns and the packages are saved.
            region_controller: The `RegionController` that owns the municipalities.
            clock: Returns the date of today; the tests pass one with a fixed date.
            citizen_controller: The facade of Citizen Management; one on the database of
                the request, that uses this controller, when None. It is built on first use,
                because `CitizenController` imports this module.
        """
        self.dao = dao
        self.creation_service = CampaignCreationService(dao, region_controller, clock)
        self.status_manager = CampaignStatusManager(dao, clock)
        self.citizen_controller = citizen_controller

    @classmethod
    def default(cls, clock: Clock = today_in_rome) -> MunicipalityController:
        """Return a controller on the database of the request."""
        return cls(MunicipalityDAO(), RegionController(RegionDAO()), clock)

    def get_available_packages(self) -> list[dict]:
        """Return the packages for the creation form: `[{"id", "name", "description"}]`."""
        return self.creation_service.start_campaign_creation()

    def create_campaign(self, campaign_data: dict, municipality_id: int) -> dict:
        """Create a campaign of the authenticated municipality (UC_GCO_1).

        The arguments are in the order of `CampaignCreationService.create_campaign`.

        Args:
            campaign_data: The fields of the form (see `CampaignCreationService`).
            municipality_id: The `user_id` of the access token.

        Returns:
            `{"campaign_id", "status", "message"}`; `status` is the name of the
            `CampaignStatus`.

        Raises:
            InvalidDataError, InconsistentDatesError, UnauthorizedError,
            DataPersistenceError: As `CampaignCreationService.create_campaign`.
        """
        campaign = self.creation_service.create_campaign(campaign_data, municipality_id)
        return {
            "campaign_id": campaign.id,
            "status": campaign.status.name,
            "message": CREATED_MESSAGE,
        }

    def list_campaigns(self, municipality_id: int) -> list[dict]:
        """Return the campaigns of the municipality, with their status brought up to date.

        A failed status update does not stop the list: it is logged, and the campaigns are
        returned with the statuses they have; the next list tries the update again.

        Args:
            municipality_id: The `user_id` of the access token.

        Returns:
            `[{"id", "name", "opening_date", "closing_date", "min_enrollments", "status",
            "packages"}]`, latest opening date first; dates in ISO text, `status` the name
            of the `CampaignStatus`, `packages` the names of the admitted packages.

        """
        self.update_status()
        return [_describe(campaign) for campaign in self.dao.list_campaigns(municipality_id)]

    def list_enrollments(self, municipality_id: int, campaign_id: int) -> list[dict]:
        """Return every enrollment of a campaign of the municipality (RF_GCO_4).

        The statuses of the campaigns are not brought up to date first: they do not change
        the list.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the dashboard.

        Returns:
            `[{"enrollment_date", "status", "package", "address", "isee_band"}]`, as
            `CitizenController.list_campaign_enrollments`: the latest first, of any status,
            without names or e-mails of the citizens.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality;
                the enrollments are not read.
            DatabaseConnectionError: The database cannot be read.
        """
        campaign = self.dao.get_campaign(campaign_id)
        if campaign is None or campaign.municipality_id != municipality_id:
            raise ForbiddenError(CAMPAIGN_NOT_OWNED_MESSAGE)
        return self._citizen().list_campaign_enrollments(campaign_id)

    def _citizen(self) -> CitizenController:
        """Return the `CitizenController`, built on the database of the request on first use.

        The one built uses this controller, so that it does not build another
        `MunicipalityController`.
        """
        if self.citizen_controller is None:
            from services.citizen.citizen_controller import CitizenController

            self.citizen_controller = CitizenController(
                CitizenDAO(), UserController(UserDAO()), municipality_controller=self
            )
        return self.citizen_controller

    def update_status(self) -> None:
        """Bring the statuses of the campaigns up to date before a list (SCD_GCO_1).

        A failed update is logged and does not stop the caller: the campaigns keep the
        statuses they have, and the next list tries again.
        """
        try:
            self.status_manager.update_statuses()
        except DataPersistenceError:
            logger.exception("Campaign statuses not updated before the list")

    def list_open_campaigns_in_provinces(
        self, region_id: int, provinces: list[str]
    ) -> list[Campaign]:
        """Return the open campaigns of a region's municipalities in the provinces (UC_GI_1).

        Args:
            region_id: The region of the municipalities.
            provinces: Province codes, for example `["NA"]`.

        Returns:
            The campaigns with their municipality and lots, by closing date and then name.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.list_open_campaigns_in_provinces(region_id, provinces)

    def get_campaign(self, campaign_id: int) -> Campaign | None:
        """Return a campaign with its municipality and packages, or None (UC_GI_1, RF_GCI_4).

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.get_campaign(campaign_id)

    def get_lot(self, lot_id: int) -> Lot | None:
        """Return a lot with its packages and its campaign's municipality, or None (UC_GI_2).

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.get_lot(lot_id)

    def list_lots(self, campaign_id: int) -> list[Lot]:
        """Return the lots of a campaign with their packages (UC_GI_1, step 4).

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.list_lots(campaign_id)

    def list_open_campaigns(self, municipality_ids: list[int]) -> list[Campaign]:
        """Return the open campaigns of these municipalities (RF_GCI_4).

        The caller brings the statuses up to date first, with `update_status`.

        Args:
            municipality_ids: The municipalities, for example those of a citizen's
                properties; repeated ids count once.

        Returns:
            The campaigns with their municipality and packages, by closing date and then
            name.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        campaigns = [
            campaign
            for municipality_id in dict.fromkeys(municipality_ids)
            for campaign in self.dao.list_open_campaigns(municipality_id)
        ]
        return sorted(
            campaigns, key=lambda campaign: (campaign.closing_date, campaign.name, campaign.id)
        )


def _describe(campaign: Campaign) -> dict:
    """Return the fields of a campaign shown on the dashboard."""
    return {
        "id": campaign.id,
        "name": campaign.name,
        "opening_date": campaign.opening_date.isoformat(),
        "closing_date": campaign.closing_date.isoformat(),
        "min_enrollments": campaign.min_enrollments,
        "status": campaign.status.name,
        "packages": [package.name for package in sorted(campaign.packages, key=_package_id)],
    }


def _package_id(package: object) -> int:
    """Sort key of the packages."""
    return package.id
