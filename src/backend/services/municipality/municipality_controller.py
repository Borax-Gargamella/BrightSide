"""Facade of the Municipality Management subsystem.

Campaign creation (RF_GCO_1), editing (RF_GCO_2) and cancellation (RF_GCO_3), the campaigns
of a municipality and their enrollments, as a list, as map points and as counts by status
and package (RF_GCO_4), and the lots formed from those enrollments (RF_GCO_6).
"""

from __future__ import annotations

import datetime
import logging
from typing import TYPE_CHECKING

from dao.citizen_dao import CitizenDAO
from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import (
    CAMPAIGN_NOT_EDITABLE_MESSAGE,
    ENROLLMENT_IN_ANOTHER_LOT_MESSAGE,
    LOT_CLOSED_MESSAGE,
    LOT_HAS_OFFERS_MESSAGE,
    MunicipalityDAOInterface,
)
from dao.region_dao import RegionDAO
from dao.user_dao import UserDAO
from errors import (
    BrightSideError,
    ConflictError,
    DataPersistenceError,
    ExternalServiceError,
    ForbiddenError,
    InconsistentDatesError,
    InvalidDataError,
)
from external.email_client import EmailClient
from external.email_client_interface import EmailClientInterface
from models.campaign import Campaign, CampaignStatus
from models.citizen import IseeBand
from models.enrollment import EnrollmentStatus
from models.lot import Lot, LotStatus
from services.municipality.campaign_creation_service import (
    SAVE_ERROR_MESSAGE,
    CampaignCreationService,
)
from services.municipality.campaign_status_manager import CampaignStatusManager
from services.municipality.campaign_validator import (
    CLOSING_BEFORE_OPENING_MESSAGE,
    CLOSING_DATE_MESSAGE,
    PACKAGE_INVALID_MESSAGE,
    parse_date,
)
from services.municipality.clock import Clock, today_in_rome
from services.region.region_controller import RegionController
from services.user.user_controller import UserController

if TYPE_CHECKING:
    from services.citizen.citizen_controller import CitizenController
    from services.installer.installer_controller import InstallerController

CREATED_MESSAGE = "Campagna creata con successo"
"""Message of step 5 of UC_GCO_1."""

CAMPAIGN_NOT_OWNED_MESSAGE = "Campagna non disponibile per il tuo Comune"
"""A campaign that does not exist or belongs to another municipality (issue #40)."""

# Campaign editing (RF_GCO_2, issue #75; docs/conventions.md 4.2).
UPDATED_MESSAGE = "Campagna modificata con successo"
CLOSING_BEFORE_TODAY_MESSAGE = (
    "Date di validità non coerenti. La Data di Chiusura non può precedere la data odierna."
)
"""The new closing date of an open campaign is before today (RAD wording TODO)."""

# Campaign cancellation (RF_GCO_3, issue #75; docs/conventions.md 4.2).
CANCELLATION_MESSAGE = "Campagna annullata con successo"
CAMPAIGN_NOT_CANCELLABLE_MESSAGE = "La campagna non può essere annullata"
"""Only a scheduled or open campaign can be cancelled (RAD wording TODO)."""
NOTIFICATION_SENT = "SENT"
NOTIFICATION_NOT_SENT = "NOT_SENT"
NOTIFICATION_NO_MEMBERS = "NO_MEMBERS"
"""Outcomes of `notify_cancellation`: e-mails sent, not sent, or no member to notify."""
CANCELLATION_SUBJECT = "Campagna {name} annullata"
"""Subject of the e-mail to the members of a cancelled campaign; `name` is the campaign's."""

# Lot management (RF_GCO_6, issue #46; docs/conventions.md 4.2).
LOT_CREATED_MESSAGE = "Lotto creato con successo"
LOT_UPDATED_MESSAGE = "Lotto aggiornato con successo"
LOT_NOT_OWNED_MESSAGE = "Lotto non disponibile per il tuo Comune"
"""A lot that does not exist or is of a campaign of another municipality."""
CAMPAIGN_CANCELLED_MESSAGE = "Campagna annullata: non è possibile creare lotti"
LOT_NAME_MISSING_MESSAGE = "Inserire il nome del lotto"
LOT_NAME_TOO_LONG_MESSAGE = "Il nome del lotto può avere al massimo 255 caratteri"
ENROLLMENTS_MISSING_MESSAGE = "Selezionare almeno un'adesione da inserire nel lotto"
OFFERS_CLOSING_DATE_MESSAGE = "Inserire una data valida per la scadenza delle offerte"
OFFERS_CLOSING_DATE_PAST_MESSAGE = (
    "La scadenza delle offerte deve essere successiva alla data odierna"
)
LOT_FIELDS_MESSAGE = (
    "Compilare tutti i campi obbligatori: nome del lotto, almeno un'adesione "
    "e una scadenza delle offerte futura."
)
"""More than one field of a new lot missing or invalid."""
LOT_UPDATE_FIELDS_MESSAGE = (
    "Compilare tutti i campi obbligatori: almeno un'adesione e una scadenza delle offerte futura."
)
"""Both fields of a lot update missing or invalid."""
ENROLLMENT_NOT_OF_CAMPAIGN_MESSAGE = (
    "Adesione non valida: selezionare le adesioni di questa campagna"
)
ENROLLMENT_WITHDRAWN_MESSAGE = "Adesione ritirata: non può essere inserita in un lotto"
NO_COORDINATES_MESSAGE = (
    "Nessuna delle adesioni selezionate ha la posizione dell'immobile: "
    "impossibile calcolare il centro del lotto"
)
LOT_NAME_MAX_LENGTH = 255
"""Longest name the `Lot.name` column accepts."""
LOT_FIELDS = ("name", "enrollment_ids", "offers_closing_date")
"""Fields of the lot form, in its order."""

logger = logging.getLogger(__name__)


class MunicipalityController:
    """Entry point of the Municipality Management subsystem for the endpoints.

    Attributes:
        dao: Persistence interface of the Municipality Management subsystem.
        creation_service: Creates the campaigns (UC_GCO_1).
        status_manager: Applies the time transitions of the campaigns (SCD_GCO_1).
        citizen_controller: Reads the enrollments, which belong to Citizen Management
            (SDD 3.2.2); built on first use when not given.
        installer_controller: Tells whether a lot has offers, which belong to Installer
            Management (SDD 3.2.2); built on first use when not given (issue #46).
        region_controller: The `RegionController` that owns the municipalities.
        clock: Returns the date of today in Europe/Rome.
        email_client: Sends the e-mails to the members of a cancelled campaign (RF_GCO_3).
    """

    def __init__(
        self,
        dao: MunicipalityDAOInterface,
        region_controller: RegionController,
        clock: Clock = today_in_rome,
        citizen_controller: CitizenController | None = None,
        installer_controller: InstallerController | None = None,
        email_client: EmailClientInterface | None = None,
    ) -> None:
        """Create the controller.

        Args:
            dao: Where the campaigns and the packages are saved.
            region_controller: The `RegionController` that owns the municipalities.
            clock: Returns the date of today; the tests pass one with a fixed date.
            citizen_controller: The facade of Citizen Management; one on the database of
                the request, that uses this controller, when None. It is built on first use,
                because `CitizenController` imports this module.
            installer_controller: The facade of Installer Management; one on the database of
                the request, that uses this controller, when None. It is built on first use,
                because `InstallerController` imports this module.
            email_client: The e-mail connector; `EmailClient`, configured from the
                environment, when None.
        """
        self.dao = dao
        self.creation_service = CampaignCreationService(dao, region_controller, clock)
        self.status_manager = CampaignStatusManager(dao, clock)
        self.citizen_controller = citizen_controller
        self.installer_controller = installer_controller
        self.region_controller = region_controller
        self.clock = clock
        self.email_client = email_client if email_client is not None else EmailClient()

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

    def update_campaign(self, municipality_id: int, campaign_id: int, campaign_data: dict) -> dict:
        """Change a campaign of the municipality according to its status (RF_GCO_2, SCD_GCO_1).

        The statuses are brought up to date first; a campaign whose stored status is out of
        date counts with the status of today. A `SCHEDULED` campaign changes every field,
        checked as at creation, and gets its status again from the opening date
        (`update_campaign()` of the statechart). An `OPEN` campaign changes only the closing
        date, not before today nor before the opening date (`update_closing_date()`); the
        other keys are ignored. A `CANCELLED` or `CLOSED` campaign does not change.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the dashboard.
            campaign_data: The fields of the form, as for `create_campaign`.

        Returns:
            The campaign as one item of `list_campaigns`, with `"message"`.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality.
            ConflictError: The campaign is cancelled or closed, also when this happened
                after the checks.
            InvalidDataError: Missing or invalid fields, or a package that is not among the
                available ones (`fields == ["package_ids"]`); for an open campaign, a
                missing or invalid closing date.
            InconsistentDatesError: Dates not consistent with today or with each other;
                for an open campaign `fields == ["closing_date"]`.
            DataPersistenceError: The database refused the writes; nothing is saved.
            DatabaseConnectionError: The database cannot be read.
        """
        self.update_status()
        campaign = self._own_campaign(municipality_id, campaign_id)
        today = self.clock()
        status = _current_status(campaign, today)
        if status in (CampaignStatus.CANCELLED, CampaignStatus.CLOSED):
            raise ConflictError(CAMPAIGN_NOT_EDITABLE_MESSAGE)
        if status is CampaignStatus.SCHEDULED:
            # Every check and read first: the new values are set after the last query.
            self.creation_service.validator.validate_campaign_data(campaign_data)
            available = {package.id for package in self.dao.get_available_packages()}
            if not set(campaign_data["package_ids"]) <= available:
                raise InvalidDataError(PACKAGE_INVALID_MESSAGE, fields=["package_ids"])
            opening_date = parse_date(campaign_data["opening_date"])
            campaign.name = campaign_data["name"].strip()
            campaign.opening_date = opening_date
            campaign.closing_date = parse_date(campaign_data["closing_date"])
            campaign.min_enrollments = campaign_data["min_enrollments"]
            campaign.status = self.creation_service.determine_initial_status(opening_date)
            package_ids = list(campaign_data["package_ids"])
        else:
            closing_date = parse_date(campaign_data.get("closing_date"))
            fields = ["closing_date"]
            if closing_date is None:
                raise InvalidDataError(CLOSING_DATE_MESSAGE, fields=fields)
            if closing_date < today:
                raise InconsistentDatesError(CLOSING_BEFORE_TODAY_MESSAGE, fields=fields)
            if closing_date < campaign.opening_date:
                raise InconsistentDatesError(CLOSING_BEFORE_OPENING_MESSAGE, fields=fields)
            campaign.closing_date = closing_date
            campaign.status = status
            package_ids = None
        try:
            campaign = self.dao.update_campaign(campaign, package_ids)
        except DataPersistenceError as error:
            logger.exception("Campaign %s not updated", campaign_id)
            raise DataPersistenceError(SAVE_ERROR_MESSAGE) from error
        logger.info("Campaign %s updated as %s", campaign_id, campaign.status.name)
        return _describe(campaign) | {"message": UPDATED_MESSAGE}

    def cancel_campaign(self, municipality_id: int, campaign_id: int) -> dict:
        """Cancel a scheduled or open campaign of the municipality (RF_GCO_3, SCD_GCO_1).

        The statuses are brought up to date first; a campaign whose stored status is out of
        date counts with the status of today (`cancel_campaign()` of the statechart). After
        the save the members are notified (`notify_cancellation()`). The lots, enrollments
        and offers of the campaign do not change.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the dashboard.

        Returns:
            `{"campaign_id", "status", "notification", "message"}`; `status` is
            `"CANCELLED"`, `notification` one of `NOTIFICATION_SENT`,
            `NOTIFICATION_NOT_SENT` and `NOTIFICATION_NO_MEMBERS`.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality.
            ConflictError: The campaign is cancelled or closed, also when this happened
                after the checks (`CAMPAIGN_NOT_CANCELLABLE_MESSAGE`).
            DataPersistenceError: The database refused the write; nothing is saved.
            DatabaseConnectionError: The database cannot be read.
        """
        self.update_status()
        campaign = self._own_campaign(municipality_id, campaign_id)
        status = _current_status(campaign, self.clock())
        if status not in (CampaignStatus.SCHEDULED, CampaignStatus.OPEN):
            raise ConflictError(CAMPAIGN_NOT_CANCELLABLE_MESSAGE)
        # No query after this line before the save: it would autoflush the new status.
        campaign.status = CampaignStatus.CANCELLED
        try:
            campaign = self.dao.update_campaign(campaign, None)
        except ConflictError as error:
            # Cancelled or closed by another request after the checks.
            raise ConflictError(CAMPAIGN_NOT_CANCELLABLE_MESSAGE) from error
        except DataPersistenceError as error:
            logger.exception("Campaign %s not cancelled", campaign_id)
            raise DataPersistenceError(SAVE_ERROR_MESSAGE) from error
        logger.info("Campaign %s cancelled", campaign_id)
        notification = self.notify_cancellation(campaign)
        return {
            "campaign_id": campaign.id,
            "status": campaign.status.name,
            "notification": notification,
            "message": CANCELLATION_MESSAGE,
        }

    def notify_cancellation(self, campaign: Campaign) -> str:
        """Tell the members of a cancelled campaign that it was cancelled (RF_GCO_3).

        The members are the citizens with an active enrollment, read through the
        `CitizenController`. Each one gets an e-mail of their own, with the campaign and its
        municipality; no member sees the others. A failure is logged and does not undo the
        cancellation. The logs hold only the id of the campaign and the number of members.

        Args:
            campaign: The campaign, already saved as `CANCELLED`.

        Returns:
            `NOTIFICATION_SENT` when the e-mails were sent, `NOTIFICATION_NO_MEMBERS` when
            the campaign has no member, `NOTIFICATION_NOT_SENT` when the members or the
            municipality cannot be read or the e-mail service fails (some members may have
            been sent theirs).
        """
        try:
            emails = self._citizen().list_campaign_member_emails(campaign.id)
            if not emails:
                logger.info("Campaign %s cancelled: no members to notify", campaign.id)
                return NOTIFICATION_NO_MEMBERS
            municipality = self.region_controller.get_municipality(campaign.municipality_id)
        except BrightSideError as error:
            logger.warning(
                "Campaign %s cancelled: members not notified, not read (%s)",
                campaign.id,
                type(error).__name__,
            )
            return NOTIFICATION_NOT_SENT
        municipality_name = municipality.name if municipality is not None else None
        try:
            self.email_client.send(
                emails,
                CANCELLATION_SUBJECT.format(name=campaign.name),
                _cancellation_text(campaign, municipality_name),
            )
        except ExternalServiceError:
            logger.warning(
                "Campaign %s cancelled: members not notified, e-mail failed (%s members)",
                campaign.id,
                len(emails),
            )
            return NOTIFICATION_NOT_SENT
        logger.info("Campaign %s cancelled: %s members notified", campaign.id, len(emails))
        return NOTIFICATION_SENT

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

    def get_enrollment_map(self, municipality_id: int, campaign_id: int) -> dict:
        """Return the map points of the enrollments of a campaign of the municipality (RF_GCO_4).

        The statuses of the campaigns are not brought up to date first, and no address is
        geocoded: only the coordinates saved with the properties are used.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the dashboard.

        Returns:
            `{"points": [{"latitude", "longitude", "package", "status"}],
            "without_location"}`: one point per enrollment of any status, the latest first,
            without personal data; `without_location` counts the enrollments whose property
            has no latitude or no longitude, or that have no energy sheet.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality;
                the enrollments are not read.
            DatabaseConnectionError: The database cannot be read.
        """
        self._own_campaign(municipality_id, campaign_id)
        points = []
        without_location = 0
        for item in self._citizen().list_campaign_enrollment_details(campaign_id):
            if item["latitude"] is None or item["longitude"] is None:
                without_location += 1
                continue
            points.append(
                {
                    "latitude": item["latitude"],
                    "longitude": item["longitude"],
                    "package": item["package"],
                    "status": item["status"],
                }
            )
        return {"points": points, "without_location": without_location}

    def enrollment_statistics(self, municipality_id: int, campaign_id: int) -> dict:
        """Return the enrollments of a campaign of the municipality counted (RF_GCO_4).

        The statuses of the campaigns are not brought up to date first: they do not change
        the counts.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the dashboard.

        Returns:
            `{"by_status": {status: count}, "by_package": {package: count},
            "low_isee_share", "active_enrollments", "min_enrollments", "threshold_reached"}`.
            `by_status` counts the enrollments of any status, with every `EnrollmentStatus`
            name in order; `by_package` counts only the active enrollments, with the name of
            every package admitted by the campaign (by id), then any other package found on an
            active enrollment. Counts are 0 when nothing matches. `low_isee_share` is the share
            of the active enrollments whose citizen is in `IseeBand.LOW`, a float from 0 to 1
            with two decimals, 0.0 without active enrollments; a citizen without an ISEE band
            is not low. `active_enrollments` is `by_status["ACTIVE"]`, `min_enrollments` that
            of the campaign, and `threshold_reached` tells whether the active enrollments are
            at least `min_enrollments` (issue #42).

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality;
                the enrollments are not read.
            DatabaseConnectionError: The database cannot be read.
        """
        campaign = self._own_campaign(municipality_id, campaign_id)
        by_status = dict.fromkeys((status.name for status in EnrollmentStatus), 0)
        by_package = dict.fromkeys(
            (package.name for package in sorted(campaign.packages, key=_package_id)), 0
        )
        low_isee = 0
        for enrollment in self._citizen().list_campaign_enrollments(campaign_id):
            by_status[enrollment["status"]] = by_status.get(enrollment["status"], 0) + 1
            if enrollment["status"] == EnrollmentStatus.ACTIVE.name:
                by_package[enrollment["package"]] = by_package.get(enrollment["package"], 0) + 1
                if enrollment["isee_band"] == IseeBand.LOW.name:
                    low_isee += 1
        active = by_status[EnrollmentStatus.ACTIVE.name]
        return {
            "by_status": by_status,
            "by_package": by_package,
            "low_isee_share": round(low_isee / active, 2) if active else 0.0,
            "active_enrollments": active,
            "min_enrollments": campaign.min_enrollments,
            "threshold_reached": active >= campaign.min_enrollments,
        }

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

    def _installer(self) -> InstallerController:
        """Return the `InstallerController`, built on the database of the request on first use.

        The one built uses this controller and its `CitizenController`, so that it does not
        build other ones.
        """
        if self.installer_controller is None:
            from services.installer.installer_controller import InstallerController

            self.installer_controller = InstallerController(
                self.region_controller, self, self._citizen()
            )
        return self.installer_controller

    def get_lot(self, lot_id: int) -> Lot | None:
        """Return a lot with its campaign and packages, or None (RF_GCO_6, UC_GI_2).

        No ownership check: the caller decides who may see the lot.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """
        return self.dao.get_lot(lot_id)

    def list_campaign_lots(self, municipality_id: int, campaign_id: int) -> dict:
        """Return the lots of a campaign of the municipality and its enrollments (RF_GCO_6).

        The statuses of the campaigns and lots are not brought up to date first.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign chosen from the dashboard.

        Returns:
            `{"campaign": {"id", "name", "status", "closing_date"}, "lots": [lot],
            "enrollments": [{"id", "enrollment_date", "package_id", "package", "address",
            "lot_id", "latitude", "longitude", "system_size"}]}`: the lots in the order they
            were formed, each as `create_lot` returns it without `message`; only the active
            enrollments, without personal data.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality.
            DatabaseConnectionError: The database cannot be read.
        """
        campaign = self._own_campaign(municipality_id, campaign_id)
        lots = self.dao.list_lots(campaign_id)
        enrollments = [
            item
            for item in self._citizen().list_campaign_enrollment_details(campaign_id)
            if item["status"] == EnrollmentStatus.ACTIVE.name
        ]
        return {
            "campaign": {
                "id": campaign.id,
                "name": campaign.name,
                "status": campaign.status.name,
                "closing_date": campaign.closing_date.isoformat(),
            },
            "lots": [
                _describe_lot(
                    lot,
                    self._installer().lot_has_offers(lot.id),
                    [item["id"] for item in enrollments if item["lot_id"] == lot.id],
                )
                for lot in lots
            ],
            "enrollments": [
                {key: value for key, value in item.items() if key != "status"}
                for item in enrollments
            ],
        }

    def create_lot(
        self,
        municipality_id: int,
        campaign_id: int,
        name: str,
        enrollment_ids: list[int],
        offers_closing_date: str | datetime.date,
    ) -> dict:
        """Form a lot of a campaign of the municipality from its enrollments (RF_GCO_6).

        Checks in this order: the campaign of the municipality, not cancelled; the fields;
        the enrollments of the campaign, active and in no lot. Then the values of the lot
        are computed from the enrollments: `member_count`, `total_power_kwp` (sum of the
        `system_size` of the energy sheets, 0 without one), `latitude` and `longitude` (mean
        of the properties that have both) and the distinct packages. The lot is `OPEN`.

        Args:
            municipality_id: The `user_id` of the access token.
            campaign_id: The campaign of the lot.
            name: The name of the lot, at most 255 characters.
            enrollment_ids: The ids of the enrollments; a repeated id counts once.
            offers_closing_date: The deadline of the offers, a date or ISO text after today.

        Returns:
            The lot: `{"id", "name", "member_count", "total_power_kwp", "latitude",
            "longitude", "status", "offers_closing_date", "packages": [{"id", "name"}],
            "has_offers", "enrollment_ids", "message"}`.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality.
            ConflictError: The campaign is cancelled, or an enrollment is already in a lot.
            InvalidDataError: Missing or invalid fields, or enrollments that are not of the
                campaign, are withdrawn, or have no property coordinates at all.
            DataPersistenceError: The database refused the writes.
            DatabaseConnectionError: The database cannot be read.
        """
        campaign = self._own_campaign(municipality_id, campaign_id)
        if campaign.status is CampaignStatus.CANCELLED:
            raise ConflictError(CAMPAIGN_CANCELLED_MESSAGE)
        name, ids, closing_date = self._lot_fields(
            enrollment_ids, offers_closing_date, name=name, with_name=True
        )
        values = self._lot_values(campaign, ids, lot_id=None)
        lot = Lot(
            name=name,
            status=LotStatus.OPEN,
            offers_closing_date=closing_date,
            campaign=campaign,
            **values,
        )
        lot = self.dao.save_lot(lot, ids)
        return _describe_lot(lot, False, sorted(ids)) | {"message": LOT_CREATED_MESSAGE}

    def update_lot(
        self,
        municipality_id: int,
        lot_id: int,
        enrollment_ids: list[int],
        offers_closing_date: str | datetime.date,
    ) -> dict:
        """Change the enrollments and the offers deadline of a lot (RF_GCO_6).

        Only while the lot is `OPEN` and has no offer. The name does not change. The values
        of the lot are computed again, as in `create_lot`; the enrollments left out leave
        the lot.

        Args:
            municipality_id: The `user_id` of the access token.
            lot_id: The lot.
            enrollment_ids: The ids of every enrollment of the lot after the change.
            offers_closing_date: The deadline of the offers, a date or ISO text after today.

        Returns:
            The lot, as `create_lot` returns it, with "Lotto aggiornato con successo".

        Raises:
            ForbiddenError: The lot does not exist or is of another municipality.
            ConflictError: The lot is closed or has offers, or an enrollment is in another
                lot.
            InvalidDataError, DataPersistenceError, DatabaseConnectionError: As
                `create_lot`.
        """
        lot = self._changeable_lot(municipality_id, lot_id)
        _, ids, closing_date = self._lot_fields(enrollment_ids, offers_closing_date)
        campaign = self.dao.get_campaign(lot.campaign_id)
        values = self._lot_values(campaign, ids, lot_id=lot.id)
        for key, value in values.items():
            setattr(lot, key, value)
        lot.offers_closing_date = closing_date
        lot = self.dao.save_lot(lot, ids)
        return _describe_lot(lot, False, sorted(ids)) | {"message": LOT_UPDATED_MESSAGE}

    def delete_lot(self, municipality_id: int, lot_id: int) -> None:
        """Delete a lot; its enrollments are in no lot again (RF_GCO_6).

        Only while the lot is `OPEN` and has no offer.

        Args:
            municipality_id: The `user_id` of the access token.
            lot_id: The lot.

        Raises:
            ForbiddenError: The lot does not exist or is of another municipality.
            ConflictError: The lot is closed or has offers.
            DataPersistenceError: The database refused the writes.
            DatabaseConnectionError: The database cannot be read.
        """
        self._changeable_lot(municipality_id, lot_id)
        if not self.dao.delete_lot(lot_id):
            raise ForbiddenError(LOT_NOT_OWNED_MESSAGE)

    def _own_campaign(self, municipality_id: int, campaign_id: int) -> Campaign:
        """Return a campaign of the municipality.

        Raises:
            ForbiddenError: The campaign does not exist or belongs to another municipality.
            DatabaseConnectionError: The database cannot be read.
        """
        campaign = self.dao.get_campaign(campaign_id)
        if campaign is None or campaign.municipality_id != municipality_id:
            raise ForbiddenError(CAMPAIGN_NOT_OWNED_MESSAGE)
        return campaign

    def _changeable_lot(self, municipality_id: int, lot_id: int) -> Lot:
        """Return a lot of the municipality that is open and has no offers.

        Raises:
            ForbiddenError: The lot does not exist or is of another municipality.
            ConflictError: The lot is closed or has offers.
            DatabaseConnectionError: The database cannot be read.
        """
        lot = self.dao.get_lot(lot_id)
        if lot is None or lot.campaign.municipality_id != municipality_id:
            raise ForbiddenError(LOT_NOT_OWNED_MESSAGE)
        if lot.status is not LotStatus.OPEN:
            raise ConflictError(LOT_CLOSED_MESSAGE)
        if self._installer().lot_has_offers(lot_id):
            raise ConflictError(LOT_HAS_OFFERS_MESSAGE)
        return lot

    def _lot_fields(
        self,
        enrollment_ids: object,
        offers_closing_date: object,
        name: object = None,
        with_name: bool = False,
    ) -> tuple[str | None, list[int], datetime.date]:
        """Check the fields of the lot form; every invalid one is reported at once.

        Returns:
            The name without the spaces around it (None without `with_name`), the ids
            without repetitions and the deadline of the offers.

        Raises:
            InvalidDataError: The invalid fields in `fields`, with the message of the field
                when only one is invalid.
        """
        messages: dict[str, str] = {}
        if with_name:
            name = name.strip() if isinstance(name, str) else ""
            if not name:
                messages["name"] = LOT_NAME_MISSING_MESSAGE
            elif len(name) > LOT_NAME_MAX_LENGTH:
                messages["name"] = LOT_NAME_TOO_LONG_MESSAGE
        ids = _ids(enrollment_ids)
        if not ids:
            messages["enrollment_ids"] = ENROLLMENTS_MISSING_MESSAGE
        closing_date = parse_date(offers_closing_date)
        if closing_date is None:
            messages["offers_closing_date"] = OFFERS_CLOSING_DATE_MESSAGE
        elif closing_date <= self.clock():
            messages["offers_closing_date"] = OFFERS_CLOSING_DATE_PAST_MESSAGE
        if messages:
            fields = [field for field in LOT_FIELDS if field in messages]
            if len(fields) == 1:
                message = messages[fields[0]]
            else:
                message = LOT_FIELDS_MESSAGE if with_name else LOT_UPDATE_FIELDS_MESSAGE
            raise InvalidDataError(message, fields=fields)
        return (name if with_name else None), ids, closing_date

    def _lot_values(self, campaign: Campaign, ids: list[int], lot_id: int | None) -> dict:
        """Check the enrollments of a lot and compute its values from them.

        Args:
            campaign: The campaign of the lot, with its packages.
            ids: The ids of the enrollments, without repetitions.
            lot_id: The lot being changed; None for a new lot.

        Returns:
            `{"member_count", "total_power_kwp", "latitude", "longitude", "packages"}`.

        Raises:
            InvalidDataError: An enrollment is not of the campaign or is withdrawn, or none
                has the coordinates of its property (on `enrollment_ids`).
            ConflictError: An enrollment is in another lot (on `enrollment_ids`).
            DatabaseConnectionError: The database cannot be read.
        """
        details = {
            item["id"]: item
            for item in self._citizen().list_campaign_enrollment_details(campaign.id)
        }
        fields = ["enrollment_ids"]
        if any(item not in details for item in ids):
            raise InvalidDataError(ENROLLMENT_NOT_OF_CAMPAIGN_MESSAGE, fields=fields)
        chosen = [details[item] for item in ids]
        if any(item["status"] != EnrollmentStatus.ACTIVE.name for item in chosen):
            raise InvalidDataError(ENROLLMENT_WITHDRAWN_MESSAGE, fields=fields)
        if any(item["lot_id"] not in (None, lot_id) for item in chosen):
            raise ConflictError(ENROLLMENT_IN_ANOTHER_LOT_MESSAGE, fields=fields)
        located = [
            item
            for item in chosen
            if item["latitude"] is not None and item["longitude"] is not None
        ]
        if not located:
            raise InvalidDataError(NO_COORDINATES_MESSAGE, fields=fields)
        package_ids = {item["package_id"] for item in chosen}
        return {
            "member_count": len(chosen),
            "total_power_kwp": round(sum(item["system_size"] or 0 for item in chosen), 2),
            "latitude": round(sum(item["latitude"] for item in located) / len(located), 6),
            "longitude": round(sum(item["longitude"] for item in located) / len(located), 6),
            "packages": [
                package
                for package in sorted(campaign.packages, key=_package_id)
                if package.id in package_ids
            ],
        }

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


def _current_status(campaign: Campaign, today: datetime.date) -> CampaignStatus:
    """Return the status the campaign has today (SCD_GCO_1).

    `update_status` only logs a failure, so the stored status may be out of date: a
    `SCHEDULED` or `OPEN` campaign after its closing date is `CLOSED`, a `SCHEDULED` one
    from its opening date is `OPEN`. `CANCELLED` and `CLOSED` never change.
    """
    if campaign.status in (CampaignStatus.CANCELLED, CampaignStatus.CLOSED):
        return campaign.status
    if campaign.closing_date < today:
        return CampaignStatus.CLOSED
    if campaign.status is CampaignStatus.SCHEDULED and campaign.opening_date <= today:
        return CampaignStatus.OPEN
    return campaign.status


def _cancellation_text(campaign: Campaign, municipality_name: str | None) -> str:
    """Return the text of the e-mail to the members of a cancelled campaign (RF_GCO_3).

    Args:
        campaign: The cancelled campaign.
        municipality_name: The name of its municipality; None when it cannot be read.

    Returns:
        Italian plain text (RAD wording TODO, `docs/conventions.md` 4.2).
    """
    municipality = f"Il Comune di {municipality_name}" if municipality_name else "Il Comune"
    opening = campaign.opening_date.strftime("%d/%m/%Y")
    closing = campaign.closing_date.strftime("%d/%m/%Y")
    return (
        "Gentile aderente,\n\n"
        f"{municipality} ha annullato la campagna di acquisto di gruppo "
        f"«{campaign.name}» (dal {opening} al {closing}), a cui avevi aderito.\n"
        "La tua adesione non sarà più usata per questa campagna.\n\n"
        "Per informazioni rivolgiti al tuo Comune.\n\n"
        "Il team BrightSide\n"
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


def _ids(value: object) -> list[int]:
    """Return the enrollment ids without repetitions, or [] when they are not valid.

    Valid ids are a non-empty list of integers greater than zero (not `True` or `False`).
    """
    if not isinstance(value, list) or not value:
        return []
    if not all(isinstance(item, int) and not isinstance(item, bool) and item > 0 for item in value):
        return []
    return list(dict.fromkeys(value))


def _describe_lot(lot: Lot, has_offers: bool, enrollment_ids: list[int]) -> dict:
    """Return the fields of a lot shown to its municipality."""
    return {
        "id": lot.id,
        "name": lot.name,
        "member_count": lot.member_count,
        "total_power_kwp": lot.total_power_kwp,
        "latitude": lot.latitude,
        "longitude": lot.longitude,
        "status": lot.status.name,
        "offers_closing_date": lot.offers_closing_date.isoformat(),
        "packages": [
            {"id": package.id, "name": package.name}
            for package in sorted(lot.packages, key=_package_id)
        ],
        "has_offers": has_offers,
        "enrollment_ids": enrollment_ids,
    }
