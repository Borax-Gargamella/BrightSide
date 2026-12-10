"""Part 1 of issue #51: size of the photovoltaic system with PVGIS mocked (RF_GCI_7)."""

from unittest.mock import create_autospec

import pytest

from errors import ExternalServiceError, InvalidDataError
from external.pvgis_client_interface import PvgisClientInterface
from models import Property
from services.citizen.plant_calculation_service import POWER_NOTE, PlantCalculationService

YIELD = 1300.0
"""kWh per kWp per year that the mocked PVGIS returns."""


def giulia_home(**changes):
    """Giulia's home of the test data (`docs/conventions.md` section 7), with changes."""
    data = {
        "address": "Via Roma 10, 80033 Cicciano (NA)",
        "roof_type": "a falda",
        "roof_orientation": "sud",
        "available_area": 30.0,
        "contracted_power": 3.0,
        "annual_consumption": 3200.0,
        "latitude": 40.9622,
        "longitude": 14.5378,
    }
    return Property(**(data | changes))


@pytest.fixture
def pvgis():
    pvgis = create_autospec(PvgisClientInterface, instance=True)
    pvgis.annual_yield_per_kwp.return_value = YIELD
    return pvgis


@pytest.fixture
def service(pvgis):
    return PlantCalculationService(pvgis)


def test_rf_gci_7_limited_by_consumption(service, pvgis):
    # 3200 / 1300 = 2.46 kWp for the consumption, 30 / 6 = 5 kWp for the roof.
    result = service.calculate_plant(giulia_home())

    pvgis.annual_yield_per_kwp.assert_called_once_with(40.9622, 14.5378, 30.0, 0.0)
    assert result == {
        "system_size": 2.0,
        "annual_yield": YIELD,
        "estimated_production": 2600.0,
        "limited_by": "consumption",
        "note": None,
    }


def test_rf_gci_7_limited_by_roof(service):
    # 6000 / 1300 = 4.62 kWp for the consumption, 12 / 6 = 2 kWp for the roof.
    result = service.calculate_plant(giulia_home(available_area=12.0, annual_consumption=6000.0))

    assert result["system_size"] == 2.0
    assert result["limited_by"] == "roof"
    assert result["estimated_production"] == 2600.0


def test_rf_gci_7_note_when_the_consumption_needs_more_than_the_contracted_power(service):
    # 6000 / 1300 = 4.62 kWp, more than the 3 kW contracted.
    result = service.calculate_plant(giulia_home(annual_consumption=6000.0))

    assert result["system_size"] == 4.5
    assert result["note"] == POWER_NOTE


def test_rf_gci_7_no_note_without_contracted_power(service):
    result = service.calculate_plant(giulia_home(annual_consumption=6000.0, contracted_power=None))

    assert result["note"] is None


@pytest.mark.parametrize(
    ("changes", "size"),
    [
        ({"available_area": 3.0}, 1.0),
        ({"annual_consumption": 500.0}, 1.0),
        ({"available_area": 0.6, "annual_consumption": 100.0}, 1.0),
    ],
)
def test_rf_gci_7_at_least_1_kwp(service, changes, size):
    assert service.calculate_plant(giulia_home(**changes))["system_size"] == size


@pytest.mark.parametrize(
    ("consumption", "size"),
    [
        (3250.0, 2.5),  # exactly 2.5 kWp
        (3249.0, 2.0),  # 2.499 kWp is rounded down
        (3899.0, 2.5),  # 2.999 kWp is rounded down
        (3900.0, 3.0),
    ],
)
def test_rf_gci_7_size_is_rounded_down_to_half_a_kwp(service, consumption, size):
    result = service.calculate_plant(giulia_home(annual_consumption=consumption))

    assert result["system_size"] == size
    assert result["limited_by"] == "consumption"


def test_rf_gci_7_roof_values_as_the_citizen_wrote_them(service, pvgis):
    service.calculate_plant(giulia_home(roof_type="Piano", roof_orientation="Sud-Est"))

    pvgis.annual_yield_per_kwp.assert_called_once_with(40.9622, 14.5378, 10.0, -45.0)


def test_rf_gci_7_no_production_at_the_roof_leaves_the_roof_limit(service, pvgis):
    pvgis.annual_yield_per_kwp.return_value = 0.0

    result = service.calculate_plant(giulia_home())

    assert result["limited_by"] == "roof"
    assert result["system_size"] == 5.0
    assert result["estimated_production"] == 0.0


def test_rf_gci_7_pvgis_down(service, pvgis):
    pvgis.annual_yield_per_kwp.side_effect = ExternalServiceError(
        "pvgis", "Il servizio di calcolo non risponde, riprovare più tardi"
    )

    with pytest.raises(ExternalServiceError) as error:
        service.calculate_plant(giulia_home())

    assert error.value.message == "Il servizio di calcolo non risponde, riprovare più tardi"


def test_rf_gci_7_position_outside_pvgis_coverage(service, pvgis):
    pvgis.annual_yield_per_kwp.side_effect = InvalidDataError(
        "Posizione non coperta dal servizio di calcolo, controllare l'indirizzo dell'immobile",
        fields=["latitude", "longitude"],
    )

    with pytest.raises(InvalidDataError) as error:
        service.calculate_plant(giulia_home())

    assert error.value.fields == ["latitude", "longitude"]


@pytest.mark.parametrize(
    "field",
    [
        "roof_type",
        "roof_orientation",
        "available_area",
        "annual_consumption",
        "latitude",
        "longitude",
    ],
)
def test_rf_gci_7_each_missing_field_is_reported(service, pvgis, field):
    with pytest.raises(InvalidDataError) as error:
        service.calculate_plant(giulia_home(**{field: None}))

    assert error.value.fields == [field]
    pvgis.annual_yield_per_kwp.assert_not_called()


@pytest.mark.parametrize(
    ("changes", "fields"),
    [
        ({"roof_type": "Falda inclinata"}, ["roof_type"]),
        ({"roof_orientation": "south"}, ["roof_orientation"]),
        ({"available_area": 0.0}, ["available_area"]),
        ({"annual_consumption": -10.0}, ["annual_consumption"]),
    ],
)
def test_rf_gci_7_invalid_values_are_reported(service, pvgis, changes, fields):
    with pytest.raises(InvalidDataError) as error:
        service.calculate_plant(giulia_home(**changes))

    assert error.value.fields == fields
    pvgis.annual_yield_per_kwp.assert_not_called()


def test_rf_gci_7_every_missing_field_is_reported_at_once(service, pvgis):
    property = Property(address="Via Napoli 2")

    with pytest.raises(InvalidDataError) as error:
        service.calculate_plant(property)

    assert error.value.fields == [
        "roof_type",
        "roof_orientation",
        "available_area",
        "annual_consumption",
        "latitude",
        "longitude",
    ]
    pvgis.annual_yield_per_kwp.assert_not_called()
