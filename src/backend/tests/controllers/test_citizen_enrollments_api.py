"""Issue #39, part 2: enrollment and energy sheet endpoints (RF_GCI_5), seed data (SQLite).

The date of today is fixed at 3 December 2026.
"""

import datetime

import pytest

from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign, Citizen, EnergySheet, Enrollment, EnrollmentStatus, Package
from seed import SEED_PASSWORD, seed_database
from services.citizen.citizen_controller import CitizenController
from services.user.user_controller import UserController

TODAY = datetime.date(2026, 12, 3)


@pytest.fixture
def seeded(database, mocker):
    seed_database()
    mocker.patch(
        "controllers.citizen_api.citizen_controller",
        lambda: CitizenController(CitizenDAO(), UserController(UserDAO()), clock=lambda: TODAY),
    )
    return database


def token_of(client, username="giulia@example.com"):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def _id(database, model, **filters):
    return database.session.query(model).filter_by(**filters).one().id


def _giulia_sheet(database):
    return _id(database, EnergySheet, citizen_id=_id(database, Citizen, email="giulia@example.com"))


def _body(database, package="Impianto + batteria", **changes):
    return {
        "campaignId": _id(database, Campaign, name="Cicciano Solare"),
        "packageId": _id(database, Package, name=package),
        "energySheetId": _giulia_sheet(database),
    } | changes


def _withdraw_giulia(database):
    database.session.query(Enrollment).filter_by(
        energy_sheet_id=_giulia_sheet(database)
    ).one().status = EnrollmentStatus.WITHDRAWN
    database.session.commit()


def test_rf_gci_5_join_gives_201_in_camel_case(client, seeded):
    _withdraw_giulia(seeded)

    response = client.post(
        "/api/citizen/enrollments",
        json=_body(seeded, citizenId=999, status="WITHDRAWN"),
        headers=token_of(client),
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body == {
        "enrollmentId": body["enrollmentId"],
        "enrollmentCount": 10,
        "message": "Adesione registrata con successo",
    }
    saved = seeded.session.get(Enrollment, body["enrollmentId"])
    assert saved.citizen.email == "giulia@example.com"
    assert saved.status is EnrollmentStatus.ACTIVE


def test_rf_gci_5_double_enrollment_gives_409(client, seeded):
    response = client.post("/api/citizen/enrollments", json=_body(seeded), headers=token_of(client))

    assert response.status_code == 409
    assert response.get_json()["error"] == {
        "code": "CONFLICT",
        "message": "Hai già aderito a questa campagna con questa scheda energetica",
        "fields": ["energySheetId"],
    }


def test_rf_gci_5_campaign_of_another_municipality_gives_403(client, seeded):
    response = client.post(
        "/api/citizen/enrollments",
        json=_body(seeded, campaignId=_id(seeded, Campaign, name="Ottaviano Solare 2027")),
        headers=token_of(client),
    )

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Campagna non disponibile nei tuoi Comuni"


def test_rf_gci_5_missing_fields_give_400_in_camel_case(client, seeded):
    missing = client.post(
        "/api/citizen/enrollments",
        json={"campaignId": _id(seeded, Campaign, name="Cicciano Solare")},
        headers=token_of(client),
    )
    assert missing.status_code == 400
    assert missing.get_json()["error"]["fields"] == ["packageId", "energySheetId"]
    assert (
        missing.get_json()["error"]["message"] == "Selezionare un pacchetto e una scheda energetica"
    )


def test_rf_gci_5_body_that_is_not_json_lists_every_field(client, seeded):
    response = client.post("/api/citizen/enrollments", data="aderisci", headers=token_of(client))

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["campaignId", "packageId", "energySheetId"]


def test_rf_gci_5_list_enrollments_and_energy_sheets_in_camel_case(client, seeded):
    headers = token_of(client)

    enrollments = client.get("/api/citizen/enrollments", headers=headers)
    sheets = client.get("/api/citizen/energy-sheets", headers=headers)

    assert enrollments.status_code == 200
    assert sheets.status_code == 200
    [enrollment] = enrollments.get_json()
    assert set(enrollment) == {
        "id",
        "enrollmentDate",
        "status",
        "campaignId",
        "campaign",
        "packageId",
        "package",
        "energySheetId",
    }
    assert enrollment["campaign"] == "Cicciano Solare"
    [sheet] = sheets.get_json()
    assert sheet == {
        "id": _giulia_sheet(seeded),
        "generationDate": "2026-11-20",
        "systemSize": 2.5,
        "recZone": "CER Cicciano",
        "propertyId": sheet["propertyId"],
        "address": "Via Roma 10, 80033 Cicciano (NA)",
        "annualConsumption": 3200.0,
        "municipalityId": sheet["municipalityId"],
        "municipality": "Cicciano",
        "province": "NA",
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/citizen/enrollments"),
        ("get", "/api/citizen/enrollments"),
        ("get", "/api/citizen/energy-sheets"),
    ],
)
def test_rf_gci_5_only_citizens_may_use_the_endpoints(client, seeded, method, path):
    call = getattr(client, method)
    assert call(path, json={}).status_code == 401
    for username in ("comune.cicciano@example.com", "solesud@example.com", "admin@example.com"):
        assert call(path, json={}, headers=token_of(client, username)).status_code == 403
