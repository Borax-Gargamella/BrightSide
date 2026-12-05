"""Offer of an installer for a lot: submit, edit, withdraw (UC_GI_2, RF_GI_2; issue #47)."""

import datetime
from collections.abc import Callable

from dao.installer_dao_interface import InstallerDAOInterface
from errors import ConflictError, DataPersistenceError, ForbiddenError, UnauthorizedError
from models.installer import Installer
from models.lot import Lot, LotStatus
from models.offer import Offer, OfferStatus
from services.installer.campaign_lot_view_service import _area
from services.installer.offer_validator import DEADLINE_PASSED_MESSAGE, OfferValidator
from services.municipality.clock import ROME
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController

ALREADY_SUBMITTED_MESSAGE = (
    "Hai già presentato un'offerta per questo lotto. "
    "Puoi modificarla o ritirarla fino alla chiusura"
)
"""UC_GI_2 flow 2.a1."""

SUBMITTED_MESSAGE = "Offerta presentata con successo"
"""UC_GI_2 step 7."""

UPDATED_MESSAGE = "Offerta modificata con successo"
"""RF_GI_2: the offer changed before the deadline (issue #47, part 3)."""

WITHDRAWN_MESSAGE = "Offerta ritirata con successo"
"""RF_GI_2: the offer withdrawn before the deadline (issue #47, part 3)."""

SAVE_FAILED_MESSAGE = "Impossibile salvare l'offerta, riprovare più tardi"
"""UC_GI_2 flow 7.a1."""

LOT_OUTSIDE_AREA_MESSAGE = "Lotto non disponibile nella tua area operativa"
"""A lot that does not exist, or outside the operating area (SR_1, `RNF_AF_2`)."""

NO_OFFER_MESSAGE = "Non hai un'offerta presentata per questo lotto"
"""Edit or withdraw without a submitted offer (issue #47, part 3)."""

Now = Callable[[], datetime.datetime]
"""A function that returns the current date and time; the tests pass one with a fixed time."""


def now_in_rome() -> datetime.datetime:
    """Return the current date and time in Europe/Rome (`docs/conventions.md` 3.3)."""
    return datetime.datetime.now(ROME)


class OfferSubmissionService:
    """Lets an installer submit, edit and withdraw their offer for a lot of their area.

    An installer has at most one offer per lot (`Offer` is unique by lot and installer):
    a withdrawn offer is submitted again by setting the same row back to `SUBMITTED`. The
    installer and the lot belong to other subsystems and are read through their controllers
    (SDD 3.2.2). Offers are only returned to the installer who made them (UC note).

    Attributes:
        dao: Persistence interface of the Installer Management subsystem (offers).
        region_controller: Reads the installer.
        municipality_controller: Reads the lot.
        validator: Checks the data of an offer and the deadline.
        now: Returns the current date and time in Europe/Rome.
    """

    def __init__(
        self,
        dao: InstallerDAOInterface,
        region_controller: RegionController,
        municipality_controller: MunicipalityController,
        validator: OfferValidator | None = None,
        now: Now = now_in_rome,
    ) -> None:
        """Create the service.

        Args:
            dao: Where the offers are saved.
            region_controller: Facade of Region Management (installers).
            municipality_controller: Facade of Municipality Management (lots).
            validator: The `OfferValidator`; a new one when None.
            now: Returns the current date and time in Europe/Rome.
        """
        self.dao = dao
        self.region_controller = region_controller
        self.municipality_controller = municipality_controller
        self.validator = validator or OfferValidator()
        self.now = now

    def start_offer_submission(self, installer_id: int, lot_id: int) -> dict:
        """Open the offer form of a lot (UC_GI_2, step 2).

        Args:
            installer_id: The `user_id` of the installer's token.
            lot_id: The lot chosen in the list of UC_GI_1.

        Returns:
            `{"lot", "already_submitted", "offer", "message"}`. `lot` is the summary of step 2
            (`_lot_summary`). With a submitted offer of the installer (flow 2.a1)
            `already_submitted` is True, `offer` is that offer (`_offer_data`) and `message`
            is `ALREADY_SUBMITTED_MESSAGE`; otherwise False, None and None.

        Raises:
            UnauthorizedError: No installer has this id any more.
            ForbiddenError: The lot does not exist or is outside the operating area.
            ConflictError: The lot is closed or its deadline has passed (flow 2.b1).
            DatabaseConnectionError: The database cannot be read.
        """
        lot = self._open_lot(installer_id, lot_id)
        offer = self._submitted_offer(installer_id, lot_id)
        return {
            "lot": _lot_summary(lot),
            "already_submitted": offer is not None,
            "offer": _offer_data(offer) if offer is not None else None,
            "message": ALREADY_SUBMITTED_MESSAGE if offer is not None else None,
        }

    def submit_offer(self, installer_id: int, lot_id: int, offer_data: dict) -> dict:
        """Save the offer of the installer with status `SUBMITTED` (UC_GI_2, steps 4-7).

        The summary of step 5 is shown by the web app before this call.

        Args:
            installer_id: The `user_id` of the installer's token.
            lot_id: The lot of the offer.
            offer_data: `{"price_per_kwp", "warranty_years", "installation_days"}`, checked
                by `OfferValidator.validate_offer`.

        Returns:
            `{"offer", "message"}`: the saved offer (`_offer_data`) and `SUBMITTED_MESSAGE`.

        Raises:
            UnauthorizedError, ForbiddenError: As `start_offer_submission`.
            ConflictError: The lot is closed (flow 2.b1), the deadline passed while the form
                was filled in (flow 4.b1), or the installer already has a submitted offer
                for the lot (flow 2.a1).
            InvalidDataError: Missing or invalid fields, all in `fields` (flow 4.a1).
            DataPersistenceError: The offer could not be saved (flow 7.a1).
        """
        lot = self._lot_of_area(installer_id, lot_id)
        _check_not_closed(lot)
        self.validator.validate_offer(offer_data, lot, self.now())
        offer = self.dao.get_offer(installer_id, lot_id)
        if offer is not None and offer.status == OfferStatus.SUBMITTED:
            raise ConflictError(ALREADY_SUBMITTED_MESSAGE)
        if offer is None:
            offer = Offer(lot_id=lot_id, installer_id=installer_id)
        _fill(offer, offer_data)
        offer.status = OfferStatus.SUBMITTED
        return {"offer": _offer_data(self._save(offer)), "message": SUBMITTED_MESSAGE}

    def update_offer(self, installer_id: int, lot_id: int, offer_data: dict) -> dict:
        """Change the submitted offer of the installer, before the deadline (RF_GI_2).

        The lot and the offer are checked before the fields: without a submitted offer the
        answer is the 409 of `NO_OFFER_MESSAGE`, even with wrong data.

        Args:
            installer_id: The `user_id` of the installer's token.
            lot_id: The lot of the offer.
            offer_data: As in `submit_offer`, with the same checks.

        Returns:
            `{"offer", "message"}`: the saved offer and `UPDATED_MESSAGE`.

        Raises:
            UnauthorizedError, ForbiddenError: As `start_offer_submission`.
            ConflictError: The lot is closed or the deadline has passed, or the installer
                has no submitted offer for the lot (`NO_OFFER_MESSAGE`).
            InvalidDataError: Missing or invalid fields, all in `fields`.
            DataPersistenceError: The offer could not be saved; it is unchanged.
        """
        lot = self._open_lot(installer_id, lot_id)
        offer = self._submitted_offer(installer_id, lot_id)
        if offer is None:
            raise ConflictError(NO_OFFER_MESSAGE)
        self.validator.validate_offer(offer_data, lot, self.now())
        _fill(offer, offer_data)
        return {"offer": _offer_data(self._save(offer)), "message": UPDATED_MESSAGE}

    def withdraw_offer(self, installer_id: int, lot_id: int) -> dict:
        """Withdraw the submitted offer of the installer, before the deadline (RF_GI_2).

        The row stays, with status `WITHDRAWN`: `submit_offer` can submit it again.

        Args:
            installer_id: The `user_id` of the installer's token.
            lot_id: The lot of the offer.

        Returns:
            `{"offer", "message"}`: the withdrawn offer and `WITHDRAWN_MESSAGE`.

        Raises:
            UnauthorizedError, ForbiddenError: As `start_offer_submission`.
            ConflictError: The lot is closed or the deadline has passed, or the installer
                has no submitted offer for the lot (`NO_OFFER_MESSAGE`).
            DataPersistenceError: The offer could not be saved; it is unchanged.
        """
        self._open_lot(installer_id, lot_id)
        offer = self._submitted_offer(installer_id, lot_id)
        if offer is None:
            raise ConflictError(NO_OFFER_MESSAGE)
        offer.status = OfferStatus.WITHDRAWN
        return {"offer": _offer_data(self._save(offer)), "message": WITHDRAWN_MESSAGE}

    def _installer(self, installer_id: int) -> Installer:
        """Return the logged-in installer, or raise `UnauthorizedError`."""
        installer = self.region_controller.get_installer(installer_id)
        if installer is None:
            raise UnauthorizedError()
        return installer

    def _lot_of_area(self, installer_id: int, lot_id: int) -> Lot:
        """Return the lot, if it is in the installer's operating area (SR_1).

        Raises:
            UnauthorizedError: No installer has this id any more.
            ForbiddenError: The lot does not exist or is outside the operating area.
        """
        installer = self._installer(installer_id)
        lot = self.municipality_controller.get_lot(lot_id)
        if lot is None:
            raise ForbiddenError(LOT_OUTSIDE_AREA_MESSAGE)
        municipality = lot.campaign.municipality
        if municipality.region_id != installer.region_id or municipality.province not in _area(
            installer.operating_area
        ):
            raise ForbiddenError(LOT_OUTSIDE_AREA_MESSAGE)
        return lot

    def _open_lot(self, installer_id: int, lot_id: int) -> Lot:
        """Return the lot of the area, if it is open and its deadline has not passed (2.b1)."""
        lot = self._lot_of_area(installer_id, lot_id)
        _check_not_closed(lot)
        if self.now().date() > lot.offers_closing_date:
            raise ConflictError(DEADLINE_PASSED_MESSAGE)
        return lot

    def _submitted_offer(self, installer_id: int, lot_id: int) -> Offer | None:
        """Return the offer of the installer for the lot if it is submitted, else None."""
        offer = self.dao.get_offer(installer_id, lot_id)
        return offer if offer is not None and offer.status == OfferStatus.SUBMITTED else None

    def _save(self, offer: Offer) -> Offer:
        """Save the offer, or raise the error of flow 7.a1."""
        try:
            return self.dao.save_offer(offer)
        except DataPersistenceError as error:
            raise DataPersistenceError(SAVE_FAILED_MESSAGE) from error


def _check_not_closed(lot: Lot) -> None:
    """Raise the error of flow 2.b1 when the municipality closed the lot."""
    if lot.status != LotStatus.OPEN:
        raise ConflictError(DEADLINE_PASSED_MESSAGE)


def _fill(offer: Offer, offer_data: dict) -> None:
    """Copy the checked data of the form into the offer."""
    offer.price_per_kwp = float(offer_data["price_per_kwp"])
    offer.warranty_years = int(offer_data["warranty_years"])
    offer.installation_days = int(offer_data["installation_days"])


def _lot_summary(lot: Lot) -> dict:
    """Return the summary of the lot shown above the form (UC_GI_2, step 2)."""
    return {
        "id": lot.id,
        "name": lot.name,
        "campaign": lot.campaign.name,
        "municipality": lot.campaign.municipality.name,
        "member_count": lot.member_count,
        "total_power_kwp": lot.total_power_kwp,
        "packages": [p.name for p in sorted(lot.packages, key=lambda package: package.id)],
        "offers_closing_date": lot.offers_closing_date.isoformat(),
    }


def _offer_data(offer: Offer) -> dict:
    """Return what the installer sees of their offer."""
    return {
        "id": offer.id,
        "lot_id": offer.lot_id,
        "price_per_kwp": offer.price_per_kwp,
        "warranty_years": offer.warranty_years,
        "installation_days": offer.installation_days,
        "status": offer.status.name,
    }
