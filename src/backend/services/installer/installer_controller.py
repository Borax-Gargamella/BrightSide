"""Facade of the Installer Management subsystem (SDD 3.2.2)."""

from dao.citizen_dao import CitizenDAO
from dao.installer_dao import InstallerDAO
from dao.installer_dao_interface import InstallerDAOInterface
from dao.user_dao import UserDAO
from services.citizen.citizen_controller import CitizenController
from services.installer.campaign_lot_view_service import CampaignLotViewService
from services.installer.offer_submission_service import (
    Now,
    OfferSubmissionService,
    now_in_rome,
)
from services.municipality.clock import Clock, today_in_rome
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController
from services.user.user_controller import UserController


class InstallerController:
    """Entry point of the Installer Management subsystem for the endpoints.

    Attributes:
        campaign_lot_view_service: Lists the campaigns and lots of the area (UC_GI_1).
        offer_submission_service: Submits, edits and withdraws the offers (UC_GI_2).
        dao: Persistence interface of the Installer Management subsystem (offers).
    """

    def __init__(
        self,
        region_controller: RegionController,
        municipality_controller: MunicipalityController,
        citizen_controller: CitizenController,
        dao: InstallerDAOInterface | None = None,
        now: Now = now_in_rome,
    ) -> None:
        """Create the controller on the facades of the subsystems it reads.

        Args:
            region_controller: Facade of Region Management (installers, municipalities).
            municipality_controller: Facade of Municipality Management (campaigns, lots).
            citizen_controller: Facade of Citizen Management (enrollments).
            dao: Persistence of the offers; an `InstallerDAO` on the database of the request
                when None (issues #46, #47).
            now: Returns the current date and time in Europe/Rome, for the deadlines.
        """
        self.campaign_lot_view_service = CampaignLotViewService(
            region_controller, municipality_controller, citizen_controller
        )
        self.dao = dao if dao is not None else InstallerDAO()
        self.offer_submission_service = OfferSubmissionService(
            self.dao,
            region_controller,
            municipality_controller,
            now=now,
        )

    @classmethod
    def default(cls, clock: Clock = today_in_rome, now: Now = now_in_rome) -> "InstallerController":
        """Return a controller on the database of the request.

        Args:
            clock: Returns the date of today, for the statuses of the campaigns.
            now: Returns the current date and time, for the offer deadlines.
        """
        return cls(
            RegionController.default(),
            MunicipalityController.default(clock),
            CitizenController(CitizenDAO(), UserController(UserDAO())),
            InstallerDAO(),
            now,
        )

    def get_operating_area(self, installer_id: int) -> dict:
        """Return the company name and the operating area of the installer (issue #45).

        Raises:
            UnauthorizedError, DatabaseConnectionError: As
                `CampaignLotViewService.get_operating_area`.
        """
        return self.campaign_lot_view_service.get_operating_area(installer_id)

    def search_campaigns(self, installer_id: int, geo_filter: str | None) -> list[dict]:
        """Return the open campaigns of the installer's operating area (UC_GI_1, steps 1-2).

        Raises:
            InvalidDataError, UnauthorizedError, DatabaseConnectionError: As
                `CampaignLotViewService.search_campaigns`.
        """
        return self.campaign_lot_view_service.search_campaigns(installer_id, geo_filter)

    def get_campaign_lots(self, installer_id: int, campaign_id: int) -> dict:
        """Return a campaign of the operating area with its lots (UC_GI_1, steps 3-4).

        Raises:
            ForbiddenError, UnauthorizedError, DatabaseConnectionError: As
                `CampaignLotViewService.get_campaign_lots`.
        """
        return self.campaign_lot_view_service.get_campaign_lots(installer_id, campaign_id)

    def start_offer_submission(self, installer_id: int, lot_id: int) -> dict:
        """Open the offer form of a lot of the operating area (UC_GI_2, step 2).

        Raises:
            UnauthorizedError, ForbiddenError, ConflictError, DatabaseConnectionError: As
                `OfferSubmissionService.start_offer_submission`.
        """
        return self.offer_submission_service.start_offer_submission(installer_id, lot_id)

    def submit_offer(self, installer_id: int, lot_id: int, offer_data: dict) -> dict:
        """Save the offer of the installer for a lot (UC_GI_2, steps 4-7).

        Raises:
            UnauthorizedError, ForbiddenError, ConflictError, InvalidDataError,
                DataPersistenceError: As `OfferSubmissionService.submit_offer`.
        """
        return self.offer_submission_service.submit_offer(installer_id, lot_id, offer_data)

    def update_offer(self, installer_id: int, lot_id: int, offer_data: dict) -> dict:
        """Change the submitted offer of the installer, before the deadline (RF_GI_2).

        Raises:
            UnauthorizedError, ForbiddenError, ConflictError, InvalidDataError,
                DataPersistenceError: As `OfferSubmissionService.update_offer`.
        """
        return self.offer_submission_service.update_offer(installer_id, lot_id, offer_data)

    def withdraw_offer(self, installer_id: int, lot_id: int) -> dict:
        """Withdraw the submitted offer of the installer, before the deadline (RF_GI_2).

        Raises:
            UnauthorizedError, ForbiddenError, ConflictError, DataPersistenceError: As
                `OfferSubmissionService.withdraw_offer`.
        """
        return self.offer_submission_service.withdraw_offer(installer_id, lot_id)

    def lot_has_offers(self, lot_id: int) -> bool:
        """Tell whether a lot has received an offer, withdrawn ones included (RF_GCO_6).

        The municipality may change or delete a lot only while this is False.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.count_offers(lot_id) > 0
