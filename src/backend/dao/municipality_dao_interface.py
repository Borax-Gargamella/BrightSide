"""Persistence interface of the Municipality Management subsystem (GCO)."""

import datetime
from abc import ABC, abstractmethod

from models.campaign import Campaign, CampaignStatus
from models.lot import Lot
from models.municipality import Municipality
from models.package import Package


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
    def get_lot(self, lot_id: int) -> Lot | None:
        """Return a lot with its packages and its campaign's municipality, or None (UC_GI_2).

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
