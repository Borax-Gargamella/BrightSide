"""Campaign creation (UC_GCO_1, SD_GCO_1)."""

import datetime
import logging

from dao.municipality_dao_interface import MunicipalityDAOInterface
from errors import DataPersistenceError, InvalidDataError, UnauthorizedError
from models.campaign import Campaign, CampaignStatus
from services.municipality.campaign_validator import (
    PACKAGE_INVALID_MESSAGE,
    CampaignValidator,
    parse_date,
)
from services.municipality.clock import Clock, today_in_rome
from services.region.region_controller import RegionController

SAVE_ERROR_MESSAGE = (
    "Impossibile salvare la campagna a causa di un errore di sistema. Riprovare più tardi"
)
"""Message of flow 5.a2, with the wording of the use case and of the test plan."""

logger = logging.getLogger(__name__)


class CampaignCreationService:
    """Coordinates the creation of a campaign by a municipality.

    Attributes:
        dao: Persistence interface of the Municipality Management subsystem.
        region_controller: Gives the authenticated municipality (Region Management).
        clock: Returns the date of today in Europe/Rome.
        validator: Checks the campaign data with the same clock.
    """

    def __init__(
        self,
        dao: MunicipalityDAOInterface,
        region_controller: RegionController,
        clock: Clock = today_in_rome,
    ) -> None:
        """Create the service.

        Args:
            dao: Where the campaigns and the packages are saved.
            region_controller: The `RegionController` that owns the municipalities.
            clock: Returns the date of today; the tests pass one with a fixed date.
        """
        self.dao = dao
        self.region_controller = region_controller
        self.clock = clock
        self.validator = CampaignValidator(clock)

    def start_campaign_creation(self) -> list[dict]:
        """Return the packages the form offers (SD_GCO_1, steps 1.1 and 2).

        Returns:
            `[{"id", "name", "description"}]`, ordered by id.
        """
        return [
            {"id": package.id, "name": package.name, "description": package.description}
            for package in self.dao.get_available_packages()
        ]

    def determine_initial_status(self, opening_date: datetime.date) -> CampaignStatus:
        """Return the status of a new campaign (SD_GCO_1 step 5.2, SCD_GCO_1).

        Args:
            opening_date: A valid opening date, today or later.

        Returns:
            `OPEN` when the campaign opens today, `SCHEDULED` when it opens later. A date
            before today is `OPEN` too: it was today when the validator read the clock, and
            midnight passed before this second reading.
        """
        if opening_date <= self.clock():
            return CampaignStatus.OPEN
        return CampaignStatus.SCHEDULED

    def create_campaign(self, campaign_data: dict, municipality_id: int) -> Campaign:
        """Check and save a new campaign of the authenticated municipality (SD_GCO_1, 3.1).

        Args:
            campaign_data: `name`, `opening_date`, `closing_date` (ISO text or dates),
                `min_enrollments` and `package_ids`, as sent by the client.
            municipality_id: The `user_id` of the access token; never a field of the body.

        Returns:
            The saved campaign.

        Raises:
            InvalidDataError: Missing or invalid fields, or a package that is not among the
                available ones (`fields == ["package_ids"]`).
            InconsistentDatesError: Dates not consistent with today or with each other.
            UnauthorizedError: The municipality of the token does not exist any more.
            DataPersistenceError: The database refused the writes; nothing is saved.
        """
        self.validator.validate_campaign_data(campaign_data)
        available = {package.id for package in self.dao.get_available_packages()}
        if not set(campaign_data["package_ids"]) <= available:
            raise InvalidDataError(PACKAGE_INVALID_MESSAGE, fields=["package_ids"])

        municipality = self.region_controller.get_authenticated_municipality(municipality_id)
        if municipality is None:
            raise UnauthorizedError()

        opening_date = parse_date(campaign_data["opening_date"])
        data = {
            "name": campaign_data["name"].strip(),
            "opening_date": opening_date,
            "closing_date": parse_date(campaign_data["closing_date"]),
            "min_enrollments": campaign_data["min_enrollments"],
            "package_ids": list(campaign_data["package_ids"]),
        }
        status = self.determine_initial_status(opening_date)
        try:
            campaign = self.dao.save_campaign(data, status, municipality)
        except DataPersistenceError as error:
            logger.exception("Campaign of municipality %s not saved", municipality_id)
            raise DataPersistenceError(SAVE_ERROR_MESSAGE) from error
        logger.info(
            "Campaign %s of municipality %s created as %s",
            campaign.id,
            municipality_id,
            status.name,
        )
        return campaign
