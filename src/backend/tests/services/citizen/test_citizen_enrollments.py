"""Issue #39, part 2: `CitizenController.join_campaign` and the lists of RF_GCI_5.

On the seed data (SQLite). The date of today is fixed at 3 December 2026. Giulia owns a
home in Cicciano, with an energy sheet already used in "Cicciano Solare".
"""

import datetime

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from errors import (
    ConflictError,
    DatabaseConnectionError,
    DataPersistenceError,
    ForbiddenError,
    InvalidDataError,
)
from models import (
    Campaign,
    Citizen,
    Credentials,
    EnergySheet,
    Enrollment,
    EnrollmentStatus,
    Municipality,
    Package,
    Property,
    Role,
)
from seed import seed_database
from services.citizen.citizen_controller import (
    ALREADY_ENROLLED_MESSAGE,
    CAMPAIGN_NOT_AVAILABLE_MESSAGE,
    CAMPAIGN_NOT_OPEN_FOR_ENROLLMENT_MESSAGE,
    ENERGY_SHEET_NOT_FOUND_MESSAGE,
    ENERGY_SHEET_OTHER_MUNICIPALITY_MESSAGE,
    ENROLLMENT_FIELDS_MESSAGE,
    ENROLLMENT_MESSAGE,
    PACKAGE_NOT_ADMITTED_MESSAGE,
    CitizenController,
)
from services.user.user_controller import UserController

TODAY = datetime.date(2026, 12, 3)


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def controller_on(today=TODAY):
    return CitizenController(CitizenDAO(), UserController(UserDAO()), clock=lambda: today)


def _one(database, model, **filters):
    return database.session.query(model).filter_by(**filters).one()


def _id(database, model, **filters):
    return _one(database, model, **filters).id


def _citizen_with_sheets(database, *municipalities):
    """A new citizen with one property and one energy sheet in each municipality."""
    citizen = Citizen(
        first_name="Anna",
        last_name="Bianchi",
        email="anna@example.com",
        credentials=Credentials(username="anna@example.com", password_hash="x", role=Role.CITIZEN),
    )
    sheets = []
    for name in municipalities:
        home = Property(
            address=f"Via Roma 1, {name}",
            annual_consumption=2800.0,
            citizen=citizen,
            municipality=_one(database, Municipality, name=name),
        )
        sheets.append(
            EnergySheet(
                generation_date=datetime.date(2026, 11, 30),
                system_size=3.0,
                property=home,
                citizen=citizen,
            )
        )
    database.session.add_all([citizen, *sheets])
    database.session.commit()
    return citizen.id, [sheet.id for sheet in sheets]


def _join(database, citizen_id, campaign, package, sheet_id, today=TODAY):
    return controller_on(today).join_campaign(
        citizen_id,
        _id(database, Campaign, name=campaign),
        _id(database, Package, name=package),
        sheet_id,
    )


def test_rf_gci_5_join_an_open_campaign(seeded):
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")

    result = _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", sheet_id)

    assert result == {
        "enrollment_id": result["enrollment_id"],
        "enrollment_count": 11,
        "message": ENROLLMENT_MESSAGE,
    }
    assert ENROLLMENT_MESSAGE == "Adesione registrata con successo"
    saved = seeded.session.get(Enrollment, result["enrollment_id"])
    assert saved.citizen_id == citizen_id
    assert saved.campaign.name == "Cicciano Solare"
    assert saved.package.name == "Solo impianto"
    assert saved.energy_sheet_id == sheet_id
    assert saved.status is EnrollmentStatus.ACTIVE
    assert saved.enrollment_date == TODAY
    assert saved.lot_id is None


def test_rf_gci_5_works_with_the_energy_sheet_of_the_test_data(seeded):
    giulia = _id(seeded, Citizen, email="giulia@example.com")
    sheet = _id(seeded, EnergySheet, citizen_id=giulia)
    # Giulia has already joined "Cicciano Solare" with her sheet: she withdraws first.
    _one(seeded, Enrollment, energy_sheet_id=sheet).status = EnrollmentStatus.WITHDRAWN
    seeded.session.commit()

    result = _join(seeded, giulia, "Cicciano Solare", "Impianto + batteria", sheet)

    assert result["enrollment_count"] == 10
    assert result["message"] == ENROLLMENT_MESSAGE


def test_rf_gci_5_campaign_not_open_is_a_conflict(seeded):
    citizen_id, [cicciano, nola] = _citizen_with_sheets(seeded, "Cicciano", "Nola")

    # "Nola Energia 2027" is scheduled from 01/03/2027.
    with pytest.raises(ConflictError) as scheduled:
        _join(seeded, citizen_id, "Nola Energia 2027", "Solo impianto", nola)
    # "Cicciano Solare" closes on 31/01/2027.
    with pytest.raises(ConflictError) as closed:
        _join(
            seeded,
            citizen_id,
            "Cicciano Solare",
            "Solo impianto",
            cicciano,
            today=datetime.date(2027, 2, 1),
        )

    assert scheduled.value.message == CAMPAIGN_NOT_OPEN_FOR_ENROLLMENT_MESSAGE
    assert closed.value.message == "La campagna non è aperta alle adesioni"
    assert seeded.session.query(Enrollment).filter_by(citizen_id=citizen_id).count() == 0


def test_rf_gci_5_package_not_admitted_is_refused(seeded):
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Battipaglia")

    # "Battipaglia Sole" admits "Solo impianto" only.
    with pytest.raises(InvalidDataError) as error:
        _join(seeded, citizen_id, "Battipaglia Sole", "Impianto + batteria", sheet_id)

    assert error.value.message == PACKAGE_NOT_ADMITTED_MESSAGE
    assert error.value.fields == ["package_id"]


def test_rf_gci_5_energy_sheet_of_another_citizen_is_refused(seeded):
    citizen_id, _ = _citizen_with_sheets(seeded, "Cicciano")
    giulia_sheet = _id(
        seeded, EnergySheet, citizen_id=_id(seeded, Citizen, email="giulia@example.com")
    )

    with pytest.raises(InvalidDataError) as error:
        _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", giulia_sheet)

    assert error.value.message == ENERGY_SHEET_NOT_FOUND_MESSAGE
    assert error.value.fields == ["energy_sheet_id"]


def test_rf_gci_5_energy_sheet_that_does_not_exist_is_refused(seeded):
    citizen_id, _ = _citizen_with_sheets(seeded, "Cicciano")

    with pytest.raises(InvalidDataError) as error:
        _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", 9999)

    assert error.value.fields == ["energy_sheet_id"]


def test_rf_gci_5_energy_sheet_of_a_property_in_another_municipality_is_refused(seeded):
    citizen_id, [_, ottaviano_sheet] = _citizen_with_sheets(seeded, "Cicciano", "Ottaviano")

    with pytest.raises(InvalidDataError) as error:
        _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", ottaviano_sheet)

    assert error.value.message == ENERGY_SHEET_OTHER_MUNICIPALITY_MESSAGE
    assert error.value.fields == ["energy_sheet_id"]


def test_rf_gci_5_double_enrollment_is_a_conflict(seeded):
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")
    _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", sheet_id)

    with pytest.raises(ConflictError) as error:
        _join(seeded, citizen_id, "Cicciano Solare", "Impianto + batteria", sheet_id)

    assert error.value.message == ALREADY_ENROLLED_MESSAGE
    assert error.value.fields == ["energy_sheet_id"]
    assert seeded.session.query(Enrollment).filter_by(citizen_id=citizen_id).count() == 1


def test_rf_gci_5_two_properties_in_the_municipality_may_join_once_each(seeded):
    citizen_id, [first, second] = _citizen_with_sheets(seeded, "Cicciano", "Cicciano")

    _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", first)
    result = _join(seeded, citizen_id, "Cicciano Solare", "Solo impianto", second)

    assert result["enrollment_count"] == 12


def test_rf_gci_5_campaign_outside_the_citizen_municipalities_is_forbidden(seeded):
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")

    for campaign_id in (_id(seeded, Campaign, name="Ottaviano Solare 2027"), 9999):
        with pytest.raises(ForbiddenError) as error:
            controller_on().join_campaign(
                citizen_id, campaign_id, _id(seeded, Package, name="Solo impianto"), sheet_id
            )
        assert error.value.message == CAMPAIGN_NOT_AVAILABLE_MESSAGE


@pytest.mark.parametrize(
    ("campaign_id", "package_id", "energy_sheet_id", "fields", "message"),
    [
        (1, None, 1, ["package_id"], "Selezionare un pacchetto"),
        (1, 1, None, ["energy_sheet_id"], "Selezionare una scheda energetica"),
        (None, 1, 1, ["campaign_id"], "Campagna non valida, tornare all'elenco"),
        (1, None, None, ["package_id", "energy_sheet_id"], ENROLLMENT_FIELDS_MESSAGE),
        (
            "1",
            True,
            0,
            ["campaign_id", "package_id", "energy_sheet_id"],
            "Dati non validi, controllare i campi evidenziati",
        ),
        (1, -2, 1.5, ["package_id", "energy_sheet_id"], ENROLLMENT_FIELDS_MESSAGE),
    ],
)
def test_rf_gci_5_missing_or_invalid_ids_are_reported(
    seeded, campaign_id, package_id, energy_sheet_id, fields, message
):
    with pytest.raises(InvalidDataError) as error:
        controller_on().join_campaign(1, campaign_id, package_id, energy_sheet_id)

    assert error.value.fields == fields
    assert error.value.message == message


def test_rf_gci_5_refused_write_is_a_persistence_error(seeded, mocker):
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")
    controller = controller_on()
    mocker.patch.object(controller.dao, "save_enrollment", side_effect=DataPersistenceError())

    with pytest.raises(DataPersistenceError):
        controller.join_campaign(
            citizen_id,
            _id(seeded, Campaign, name="Cicciano Solare"),
            _id(seeded, Package, name="Solo impianto"),
            sheet_id,
        )


def test_rf_gci_5_list_enrollments(seeded):
    giulia = _id(seeded, Citizen, email="giulia@example.com")

    assert controller_on().list_enrollments(giulia) == [
        {
            "id": _id(seeded, Enrollment, citizen_id=giulia),
            "enrollment_date": "2026-11-21",
            "status": "ACTIVE",
            "campaign_id": _id(seeded, Campaign, name="Cicciano Solare"),
            "campaign": "Cicciano Solare",
            "package_id": _id(seeded, Package, name="Impianto + batteria"),
            "package": "Impianto + batteria",
            "energy_sheet_id": _id(seeded, EnergySheet, citizen_id=giulia),
        }
    ]


def test_rf_gci_5_list_energy_sheets(seeded):
    giulia = _id(seeded, Citizen, email="giulia@example.com")
    sheet = _one(seeded, EnergySheet, citizen_id=giulia)

    assert controller_on().list_energy_sheets(giulia) == [
        {
            "id": sheet.id,
            "generation_date": "2026-11-20",
            "system_size": 2.5,
            "rec_zone": "CER Cicciano",
            "property_id": sheet.property_id,
            "address": "Via Roma 10, 80033 Cicciano (NA)",
            "annual_consumption": 3200.0,
            "municipality_id": _id(seeded, Municipality, name="Cicciano"),
            "municipality": "Cicciano",
            "province": "NA",
        }
    ]


def test_rf_gci_5_energy_sheet_of_a_property_without_municipality(seeded):
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")
    seeded.session.get(EnergySheet, sheet_id).property.municipality = None
    seeded.session.commit()

    [sheet] = controller_on().list_energy_sheets(citizen_id)

    assert (sheet["municipality_id"], sheet["municipality"], sheet["province"]) == (
        None,
        None,
        None,
    )


def test_rf_gci_5_failed_status_update_does_not_let_a_closed_campaign_be_joined(seeded, mocker):
    # PR #64 review: `update_status()` logs a failed update and goes on, so "Cicciano Solare"
    # stays stored as OPEN after its closing date (31/01/2027).
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")
    controller = controller_on(datetime.date(2027, 2, 1))
    mocker.patch.object(
        controller.municipality_controller.status_manager,
        "update_statuses",
        side_effect=DataPersistenceError(),
    )

    with pytest.raises(ConflictError) as error:
        controller.join_campaign(
            citizen_id,
            _id(seeded, Campaign, name="Cicciano Solare"),
            _id(seeded, Package, name="Solo impianto"),
            sheet_id,
        )

    assert error.value.message == CAMPAIGN_NOT_OPEN_FOR_ENROLLMENT_MESSAGE
    assert _one(seeded, Campaign, name="Cicciano Solare").status.name == "OPEN"
    assert seeded.session.query(Enrollment).filter_by(citizen_id=citizen_id).count() == 0


def test_rf_gci_5_failed_count_saves_nothing(seeded, mocker):
    # PR #64 review: the count runs before the save, so a failed count leaves no enrollment
    # that a retry would then refuse as a double enrollment.
    citizen_id, [sheet_id] = _citizen_with_sheets(seeded, "Cicciano")
    controller = controller_on()
    mocker.patch.object(
        controller.dao, "count_campaign_enrollments", side_effect=DatabaseConnectionError()
    )

    with pytest.raises(DatabaseConnectionError):
        controller.join_campaign(
            citizen_id,
            _id(seeded, Campaign, name="Cicciano Solare"),
            _id(seeded, Package, name="Solo impianto"),
            sheet_id,
        )

    assert seeded.session.query(Enrollment).filter_by(citizen_id=citizen_id).count() == 0
