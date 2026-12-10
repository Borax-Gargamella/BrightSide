"""Persistence interface of the Municipality Management subsystem (GCO)."""

import datetime
from abc import ABC, abstractmethod

from models.campaign import Campaign, CampaignStatus
from models.lot import Lot
from models.municipality import Municipality
from models.package import Package

ENROLLMENT_IN_ANOTHER_LOT_MESSAGE = "Adesione già inserita in un altro lotto"
"""An enrollment that is already in another lot (RF_GCO_6, issue #46)."""

LOT_CLOSED_MESSAGE = "Lotto non modificabile: le offerte sono chiuse"
"""A lot whose offers are closed cannot be changed or deleted (RF_GCO_6, issue #46)."""

LOT_HAS_OFFERS_MESSAGE = "Lotto non modificabile: ha già ricevuto offerte"
"""A lot that has received an offer cannot be changed or deleted (RF_GCO_6, issue #46)."""

CAMPAIGN_NOT_EDITABLE_MESSAGE = "La campagna non può più essere modificata"
"""A cancelled or closed campaign cannot be changed (RF_GCO_2, issue #75; RAD wording TODO)."""


class MunicipalityDAOInterface(ABC):
    """Operations of `MunicipalityController` on its entities.

    Entities (SDD 3.2.2): `Campaign`, `Lot`, `Package`.
    Each feature issue adds its methods here and in `MunicipalityDAO`.
    """

    @abstractmethod
    def get_available_packages(self) -> list[Package]:
        """Return every package a campaign can admit, ordered by id (SD_GCO_1, step 2)."""

    @abstractmethod
    def save_campaign(
        self, campaign_data: dict, status: CampaignStatus, municipality: Municipality
    ) -> Campaign:
        """Save a new campaign with its packages in one transaction (SD_GCO_1, step 5.4).

        Args:
            campaign_data: `name`, `opening_date`, `closing_date` (dates), `min_enrollments`
                and `package_ids`, already validated.
            status: The initial status.
            municipality: The municipality that publishes the campaign.

        Returns:
            The saved campaign, with its id.

        Raises:
            DataPersistenceError: The database refused the writes, or a package id is no
                longer in the database; nothing is saved.
        """

    @abstractmethod
    def update_campaign(self, campaign: Campaign, package_ids: list[int] | None) -> Campaign:
        """Save the changed values of a campaign in one transaction (RF_GCO_2, issue #75).

        The campaign row is locked first, and its stored status must still be `SCHEDULED`
        or `OPEN` before anything is written: a campaign cancelled or closed after the
        caller's checks is not changed.

        Args:
            campaign: The campaign, read with `get_campaign`, with its new values already
                set and checked. The caller sets them after its last query: a query in
                between would autoflush them before the check.
            package_ids: The ids of the admitted packages after the change; None keeps the
                packages the campaign has.

        Returns:
            The saved campaign.

        Raises:
            ConflictError: The stored status is `CANCELLED` or `CLOSED`
                (`CAMPAIGN_NOT_EDITABLE_MESSAGE`); nothing is saved.
            DataPersistenceError: The database refused the writes, or a package id is no
                longer in the database; nothing is saved.
        """

    @abstractmethod
    def list_campaigns(self, municipality_id: int) -> list[Campaign]:
        """Return the campaigns of a municipality, the latest opening date first."""

    @abstractmethod
    def update_campaign_statuses(self, today: datetime.date) -> int:
        """Apply the time transitions of the `Campaign` statechart (SCD_GCO_1).

        `SCHEDULED` becomes `OPEN` from the opening date; `SCHEDULED` and `OPEN` become
        `CLOSED` after the closing date. `CANCELLED` and `CLOSED` never change.

        Args:
            today: The date of today in Europe/Rome.

        Returns:
            How many campaigns changed status.

        Raises:
            DataPersistenceError: The database refused the writes; nothing is changed.
        """

    @abstractmethod
    def list_open_campaigns_in_provinces(
        self, region_id: int, provinces: list[str]
    ) -> list[Campaign]:
        """Return the open campaigns of a region's municipalities in these provinces (UC_GI_1).

        Args:
            region_id: The region of the municipalities, the installer's region.
            provinces: Province codes of the municipalities, for example `["NA"]`.

        Returns:
            The campaigns with status `OPEN`, by closing date and then name, with their
            municipality and their lots loaded.

        Raises:
            DatabaseConnectionError: The database cannot be read (UC_GI_1, flow 2.b1).
        """

    @abstractmethod
    def get_campaign(self, campaign_id: int) -> Campaign | None:
        """Return a campaign with its municipality and packages, or None (UC_GI_1, step 4).

        The packages are loaded too, for the campaign details of the app (RF_GCI_4).

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def list_lots(self, campaign_id: int) -> list[Lot]:
        """Return the lots of a campaign with their packages, in the order they were formed.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def list_open_campaigns(self, municipality_id: int) -> list[Campaign]:
        """Return the open campaigns of a municipality (RF_GCI_4).

        Args:
            municipality_id: The municipality that published the campaigns.

        Returns:
            The campaigns with status `OPEN`, by closing date and then name, with their
            municipality and their packages loaded.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def get_lot(self, lot_id: int) -> Lot | None:
        """Return a lot with its packages, campaign and municipality, or None (RF_GCO_6, UC_GI_2).

        UC_GI_2 reads the municipality of the campaign to check the operating area.

        Raises:
            DatabaseConnectionError: The database cannot be read.
        """

    @abstractmethod
    def save_lot(self, lot: Lot, enrollment_ids: list[int]) -> Lot:
        """Save a new or changed lot and its enrollments in one transaction (RF_GCO_6).

        The `lot_package` rows follow `lot.packages`. The enrollments of the lot that are not
        in `enrollment_ids` leave it (`lot_id` back to None); those in `enrollment_ids` join
        it. An enrollment joins only if it is of the lot's campaign, `ACTIVE`, and in no lot
        or already in this one. For a lot that is already saved, the lot row is locked and the
        lot must still be `OPEN` and without offers before anything is written.

        Args:
            lot: The lot, new or read with `get_lot`, with every value already computed.
            enrollment_ids: The ids of the enrollments of the lot, without repetitions.

        Returns:
            The saved lot, with its id.

        Raises:
            ConflictError: An enrollment can no longer join the lot, for example because
                another lot took it after the caller's checks (`ENROLLMENT_IN_ANOTHER_LOT_
                MESSAGE`, on `enrollment_ids`); a saved lot that is no longer `OPEN`
                (`LOT_CLOSED_MESSAGE`) or has received an offer (`LOT_HAS_OFFERS_MESSAGE`).
                Nothing is saved.
            DataPersistenceError: The database refused the writes; nothing is saved.
        """

    @abstractmethod
    def delete_lot(self, lot_id: int) -> bool:
        """Delete a lot and its `lot_package` rows; its enrollments leave it (RF_GCO_6).

        The lot row is locked first, and the lot must still be `OPEN` and without offers.

        Returns:
            True when the lot was deleted, False when it does not exist.

        Raises:
            ConflictError: The lot is no longer `OPEN` (`LOT_CLOSED_MESSAGE`) or has received
                an offer (`LOT_HAS_OFFERS_MESSAGE`); nothing is deleted.
            DataPersistenceError: The database refused the writes; nothing is deleted.
        """
