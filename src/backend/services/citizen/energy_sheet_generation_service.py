"""Energy sheet generation of a property of the citizen (UC_GCI_15, SD_GCI_15, issue #48)."""

from dao.citizen_dao_interface import CitizenDAOInterface
from errors import (
    SYSTEM_ERROR_MESSAGE,
    DataPersistenceError,
    ForbiddenError,
    InvalidDataError,
    NotFoundError,
    UnauthorizedError,
)
from external.pvgis_client import PvgisClient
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

SAVED_MESSAGE = "Scheda energetica salvata con successo"
"""Step 4 (SD_GCI_15, 4.6)."""

SAVE_ERROR_MESSAGE = SYSTEM_ERROR_MESSAGE
"""Flow 4.b1, "Errore di sistema, riprovare più tardi" (SD_GCI_15, 4.b2)."""

_TEXT_FIELDS = ("address", "roof_type", "roof_orientation")
"""Fields that are missing when None or empty (only spaces too); the others when None."""


class EnergySheetGenerationService:
    """Shows the data of a property of the citizen and saves its energy sheet (UC_GCI_15).

    Attributes:
        dao: Persistence interface of the Citizen Management subsystem.
        citizen_id: The `user_id` of the access token, the authenticated citizen.
        plant_calculation: Gives the size of the photovoltaic system (RF_GCI_7).
        clock: Returns the date of today in Europe/Rome, the generation date.
    """

    def __init__(
        self,
        dao: CitizenDAOInterface,
        citizen_id: int,
        plant_calculation: PlantCalculationService | None = None,
        clock: Clock = today_in_rome,
    ) -> None:
        """Create the service for the authenticated citizen.

        Args:
            dao: The citizen DAO.
            citizen_id: The `user_id` of the access token.
            plant_calculation: The calculation of RF_GCI_7, mocked in the tests; when None,
                one on `PvgisClient`, as in `CitizenController`.
            clock: The date of today; the tests pass one with a fixed date.
        """
        self.dao = dao
        self.citizen_id = citizen_id
        self.plant_calculation = plant_calculation or PlantCalculationService(PvgisClient())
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

    def generate_energy_sheet(self, property_data: dict) -> dict:
        """Generate the energy sheet of a property of the citizen and save it (steps 3-4).

        Only the id of `property_data` is used: the property is read again from the
        database, its owner checked and its completeness checked again (step 4), because
        the client may send anything. The size of the system comes from
        `PlantCalculationService.calculate_plant` before anything is written, so a PVGIS
        failure saves nothing. `generation_date` is today; `battery_benefit`, `incentives`
        and `rec_zone` stay empty. Each call adds a new sheet.

        Args:
            property_data: The data of the summary (`start_sheet_generation`), with `id`.

        Returns:
            `{"energy_sheet_id", "message": "Scheda energetica salvata con successo"}`.

        Raises:
            NotFoundError: No property has this id.
            ForbiddenError: The property belongs to another citizen.
            InvalidDataError: Data of the property missing, listed in `fields`; also data
                that the calculation does not accept (RF_GCI_7).
            UnauthorizedError: The citizen of the token does not exist any more.
            ExternalServiceError: PVGIS fails or does not answer in time.
            DataPersistenceError: The database refused the sheet (flow 4.b1).
        """
        item = self._own_property(property_data.get("id"))
        data = self._describe(item)
        self._require_complete(data)
        citizen = self.dao.get_authenticated_citizen(self.citizen_id)
        if citizen is None:
            raise UnauthorizedError()
        data["system_size"] = self.plant_calculation.calculate_plant(item)["system_size"]
        data["generation_date"] = self.clock()
        try:
            sheet = self.dao.save_energy_sheet(data, item, citizen)
        except DataPersistenceError as error:
            raise DataPersistenceError(SAVE_ERROR_MESSAGE) from error
        return {"energy_sheet_id": sheet.id, "message": SAVED_MESSAGE}

    def cancel_generation(self) -> None:
        """Cancel the generation from the summary (flow 3.a1-3.a2, SD_GCI_15 1.a2).

        Nothing was written before the confirmation, so there is nothing to undo: the app
        goes back to `MyPropertiesView` (`redirectToUserArea()`) without calling the server.
        """

    def get_energy_sheet(self, energy_sheet_id: int) -> dict:
        """Return an energy sheet of the citizen, as `EnergySheetView` shows it (issue #48).

        Args:
            energy_sheet_id: The id of the energy sheet.

        Returns:
            `{"id", "generation_date"` (ISO date), `"system_size"` (kWp),
            `"battery_benefit", "incentives", "rec_zone"` (None when empty),
            `"property_id", "address"}`.

        Raises:
            NotFoundError: No energy sheet has this id.
            ForbiddenError: The energy sheet belongs to another citizen.
            DatabaseConnectionError: The database cannot be read.
        """
        sheet = self.dao.get_energy_sheet(energy_sheet_id)
        if sheet is None:
            raise NotFoundError()
        if sheet.citizen_id != self.citizen_id:
            raise ForbiddenError()
        return {
            "id": sheet.id,
            "generation_date": sheet.generation_date.isoformat(),
            "system_size": sheet.system_size,
            "battery_benefit": sheet.battery_benefit,
            "incentives": sheet.incentives,
            "rec_zone": sheet.rec_zone,
            "property_id": sheet.property_id,
            "address": sheet.property.address,
        }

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
