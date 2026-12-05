"""Time transitions of the `Campaign` statechart (SCD_GCO_1)."""

from dao.municipality_dao_interface import MunicipalityDAOInterface
from services.municipality.clock import Clock, today_in_rome


class CampaignStatusManager:
    """Keeps the stored status of the campaigns in line with the date of today.

    There is no scheduler on Render's free plan, so the transitions are applied before the
    campaigns are read: `SCHEDULED` → `OPEN` on the opening date, `SCHEDULED` or `OPEN` →
    `CLOSED` the day after the closing date. `CANCELLED` and `CLOSED` are final.

    Attributes:
        dao: Persistence interface of the Municipality Management subsystem.
        clock: Returns the date of today in Europe/Rome.
    """

    def __init__(self, dao: MunicipalityDAOInterface, clock: Clock = today_in_rome) -> None:
        """Create the manager.

        Args:
            dao: Where the campaigns are saved.
            clock: Returns the date of today; the tests pass one with a fixed date.
        """
        self.dao = dao
        self.clock = clock

    def update_statuses(self) -> int:
        """Apply the transitions that are due today.

        Returns:
            How many campaigns changed status.

        Raises:
            DataPersistenceError: The database refused the writes; nothing is changed.
        """
        return self.dao.update_campaign_statuses(self.clock())
