"""Energy sheet generation of a property of the citizen (UC_GCI_15, SD_GCI_15, issue #48)."""

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import ForbiddenError, InvalidDataError, NotFoundError
from models.property import Property
from services.citizen.plant_calculation_service import PlantCalculationService
from services.municipality.clock import Clock, today_in_rome

REQUIRED_FIELDS = (
    "address",
    "roof_type",
    "roof_orientation",
    "available_area",
    "contracted_power",
    "annual_consumption",
)
"""Data of the property the sheet needs, in the order of the note of SD_GCI_15."""

INCOMPLETE_DATA_MESSAGE = "Dati dell'immobile incompleti: completali prima di generare la scheda"
"""Flow 2.a1: the missing data are in `fields`, and the app shows their labels."""

_TEXT_FIELDS = ("address", "roof_type", "roof_orientation")
"""Fields that are missing when None or empty (only spaces too); the others when None."""


class EnergySheetGenerationService:
    """Shows the data of a property of the citizen and saves its energy sheet (UC_GCI_15).

    Attributes:
        dao: Persistence interface of the Citizen Management subsystem.
        plant_calculation: Gives the size of the photovoltaic system (RF_GCI_7).
        citizen_id: The `user_id` of the access token, the authenticated citizen.
        clock: Returns the date of today in Europe/Rome, the generation date.
    """

    def __init__(
        self,
        dao: CitizenDAOInterface,
        plant_calculation: PlantCalculationService,
        citizen_id: int,
        clock: Clock = today_in_rome,
    ) -> None:
        """Create the service for the authenticated citizen.

        Args:
            dao: The citizen DAO.
            plant_calculation: The calculation of RF_GCI_7, mocked in the tests.
            citizen_id: The `user_id` of the access token.
            clock: The date of today; the tests pass one with a fixed date.
        """
        self.dao = dao
        self.plant_calculation = plant_calculation
        self.citizen_id = citizen_id
        self.clock = clock

    def start_sheet_generation(self, property_id: int) -> dict:
        """Return the summary of the data of a property of the citizen (steps 1-2).

        Args:
            property_id: The id of the property selected in `MyPropertiesView`.

        Returns:
            `{"property_data": {"id", "address", "roof_type", "roof_orientation",
            "available_area", "contracted_power", "annual_consumption"}}`.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen.
            InvalidDataError: Data of the property missing (flow 2.a1), listed in `fields`.
        """
        property_data = self._describe(self._own_property(property_id))
        self._require_complete(property_data)
        return {"property_data": property_data}

    def check_data_completeness(self, property_data: dict) -> list[str]:
        """Return the data the energy sheet needs that are missing (step 4).

        The address, the roof type and the roof orientation are missing when None or empty
        (only spaces too); the available area, the contracted power and the annual
        consumption when None. The formal validity of the values is checked when they are
        entered (RF_GCI_1, RF_GCI_2), not here.

        Args:
            property_data: The data of the property, with the keys of `REQUIRED_FIELDS`;
                a missing key counts as a missing datum.

        Returns:
            The missing fields in `REQUIRED_FIELDS` order; empty when the data are complete.
        """
        missing = []
        for field in REQUIRED_FIELDS:
            value = property_data.get(field)
            if field in _TEXT_FIELDS:
                if not isinstance(value, str) or not value.strip():
                    missing.append(field)
            elif value is None:
                missing.append(field)
        return missing

    def _require_complete(self, property_data: dict) -> None:
        """Raise `InvalidDataError` with the missing fields, if any (flow 2.a1)."""
        missing = self.check_data_completeness(property_data)
        if missing:
            raise InvalidDataError(INCOMPLETE_DATA_MESSAGE, fields=missing)

    def _own_property(self, property_id: int) -> Property:
        """Return the property, if it belongs to the citizen.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen.
        """
        if not isinstance(property_id, int) or isinstance(property_id, bool):
            raise NotFoundError()
        item = self.dao.get_property_data(property_id)
        if item is None:
            raise NotFoundError()
        if item.citizen_id != self.citizen_id:
            raise ForbiddenError()
        return item

    @staticmethod
    def _describe(item: Property) -> dict:
        """Return the data of the property shown in the summary of step 2."""
        return {
            "id": item.id,
            "address": item.address,
            "roof_type": item.roof_type,
            "roof_orientation": item.roof_orientation,
            "available_area": item.available_area,
            "contracted_power": item.contracted_power,
            "annual_consumption": item.annual_consumption,
        }
