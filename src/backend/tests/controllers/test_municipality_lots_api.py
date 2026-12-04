"""Issue #46: lot endpoints of the municipality API (RF_GCO_6) on the seed data (SQLite).

"Cicciano Solare" (Cicciano) has ten geocoded enrollments in no lot, Giulia's and nine of
other citizens; each test adds the enrollments it needs. "Lotto 1" of "Ottaviano Solare 2027"
(Ottaviano) has an offer, "Lotto 2" none.
"""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from models import (
    Campaign,
    Citizen,
    EnergySheet,
    Enrollment,
    EnrollmentStatus,
    Installer,
    Lot,
    Offer,
    OfferStatus,
    Package,
    Property,
)
from seed import SEED_PASSWORD, seed_database
from services.installer.installer_controller import InstallerController

FUTURE = "2099-01-20"
LOT_KEYS = {
    "id",
    "name",
    "memberCount",
    "totalPowerKwp",
    "latitude",
    "longitude",
    "status",
    "offersClosingDate",
    "packages",
    "hasOffers",
    "enrollmentIds",
}
ENROLLMENT_KEYS = {
    "id",
    "enrollmentDate",
    "packageId",
    "package",
    "address",
    "lotId",
    "latitude",
    "longitude",
    "systemSize",
}


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


@pytest.fixture
def cicciano(client, seeded):
    return login(client, "comune.cicciano@example.com")


@pytest.fixture
def ottaviano(client, seeded):
    return login(client, "comune.ottaviano@example.com")


def _campaign(name="Cicciano Solare"):
    return Campaign.query.filter_by(name=name).one()


def lots_url(name="Cicciano Solare"):
    return f"/api/municipality/campaigns/{_campaign(name).id}/lots"


def lot_url(lot_id):
    return f"/api/municipality/lots/{lot_id}"


def _lot_id(name):
    return Lot.query.filter_by(name=name).one().id


def _enroll(database, campaign_name="Cicciano Solare", system_size=3.0, coordinates=(41.0, 15.0)):
    giulia = database.session.query(Citizen).filter_by(email="giulia@example.com").one()
    campaign = _campaign(campaign_name)
    home = Property(
        address="Via Esempio 2, 80033 Cicciano (NA)",
        latitude=coordinates[0],
        longitude=coordinates[1],
        citizen=giulia,
        municipality=campaign.municipality,
    )
    sheet = EnergySheet(
        generation_date=datetime.date(2026, 11, 22),
        system_size=system_size,
        property=home,
        citizen=giulia,
    )
    enrollment = Enrollment(
        enrollment_date=datetime.date(2026, 11, 23),
        status=EnrollmentStatus.ACTIVE,
        citizen=giulia,
        campaign=campaign,
        package=database.session.query(Package).filter_by(name="Solo impianto").one(),
        energy_sheet=sheet,
    )
    database.session.add_all([home, sheet, enrollment])
    database.session.commit()
    return enrollment.id


def _giulia_enrollment_id():
    giulia = Citizen.query.filter_by(email="giulia@example.com").one()
    return Enrollment.query.filter_by(campaign_id=_campaign().id, citizen_id=giulia.id).one().id


def _post(client, headers, ids, name="Lotto Centro", deadline=FUTURE):
    return client.post(
        lots_url(),
        headers=headers,
        json={"name": name, "enrollmentIds": ids, "offersClosingDate": deadline},
    )


def test_rf_gco_6_api_create_lot_in_camel_case(client, seeded, cicciano):
    giulia = _giulia_enrollment_id()
    other = _enroll(seeded, system_size=3.5, coordinates=(40.9822, 14.5578))

    response = _post(client, cicciano, [giulia, other])

    assert response.status_code == 201
    body = response.get_json()
    assert set(body) == LOT_KEYS | {"message"}
    assert body["message"] == "Lotto creato con successo"
    assert (body["name"], body["memberCount"], body["totalPowerKwp"]) == ("Lotto Centro", 2, 6.0)
    assert (body["latitude"], body["longitude"]) == (40.9722, 14.5478)
    assert (body["status"], body["offersClosingDate"], body["hasOffers"]) == ("OPEN", FUTURE, False)
    assert [package["name"] for package in body["packages"]] == [
        "Solo impianto",
        "Impianto + batteria",
    ]
    assert body["enrollmentIds"] == sorted([giulia, other])
    assert Lot.query.filter_by(name="Lotto Centro").one().id == body["id"]


def test_rf_gco_6_api_enrollment_already_in_a_lot_gives_409(client, seeded, cicciano):
    giulia = _giulia_enrollment_id()
    _post(client, cicciano, [giulia], name="Lotto Nord")

    response = _post(client, cicciano, [_enroll(seeded), giulia])

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {
            "code": "CONFLICT",
            "message": "Adesione già inserita in un altro lotto",
            "fields": ["enrollmentIds"],
        }
    }


def test_rf_gco_6_api_enrollment_of_another_campaign_gives_400(client, seeded, cicciano):
    other = _enroll(seeded, "Battipaglia Sole")

    response = _post(client, cicciano, [_giulia_enrollment_id(), other])

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Adesione non valida: selezionare le adesioni di questa campagna",
        "fields": ["enrollmentIds"],
    }


def test_rf_gco_6_api_past_offers_closing_date_gives_400(client, cicciano):
    response = _post(client, cicciano, [_giulia_enrollment_id()], deadline="2020-01-01")

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "La scadenza delle offerte deve essere successiva alla data odierna",
        "fields": ["offersClosingDate"],
    }


def test_rf_gco_6_api_missing_fields_are_reported_together(client, cicciano):
    response = client.post(lots_url(), headers=cicciano, json={})

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == ["name", "enrollmentIds", "offersClosingDate"]
    assert response.get_json()["error"]["message"] == (
        "Compilare tutti i campi obbligatori: nome del lotto, almeno un'adesione "
        "e una scadenza delle offerte futura."
    )


def test_rf_gco_6_api_create_lot_on_a_foreign_campaign_gives_403(client, cicciano):
    response = client.post(
        lots_url("Ottaviano Solare 2027"),
        headers=cicciano,
        json={"name": "Lotto", "enrollmentIds": [1], "offersClosingDate": FUTURE},
    )

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Campagna non disponibile per il tuo Comune"


def test_rf_gco_6_api_list_lots_in_camel_case(client, ottaviano):
    response = client.get(lots_url("Ottaviano Solare 2027"), headers=ottaviano)

    assert response.status_code == 200
    body = response.get_json()
    assert body["campaign"] == {
        "id": _campaign("Ottaviano Solare 2027").id,
        "name": "Ottaviano Solare 2027",
        "status": "OPEN",
        "closingDate": "2027-03-31",
    }
    assert [set(lot) for lot in body["lots"]] == [LOT_KEYS] * 3
    assert [lot["hasOffers"] for lot in body["lots"]] == [True, False, False]
    assert [lot["memberCount"] for lot in body["lots"]] == [8, 12, 6]
    assert {"id", "name"} == set(body["lots"][0]["packages"][0])
    assert len(body["enrollments"]) == 26
    assert {frozenset(item) for item in body["enrollments"]} == {frozenset(ENROLLMENT_KEYS)}


def test_rf_gco_6_api_list_lots_has_no_personal_data(client, cicciano):
    response = client.get(lots_url(), headers=cicciano)

    assert response.status_code == 200
    assert response.get_json()["lots"] == []
    for identifier in ("Giulia", "Esposito", "giulia@example.com", "LOWER_MIDDLE"):
        assert identifier not in response.get_data(as_text=True)


@pytest.mark.parametrize("path", ["Ottaviano Solare 2027", None])
def test_rf_gco_6_api_list_lots_of_a_foreign_or_unknown_campaign_gives_403(client, cicciano, path):
    url = lots_url(path) if path else "/api/municipality/campaigns/999999/lots"

    response = client.get(url, headers=cicciano)

    assert response.status_code == 403
    assert response.get_json()["error"]["message"] == "Campagna non disponibile per il tuo Comune"


def test_rf_gco_6_api_update_lot_recomputes_it(client, seeded, cicciano):
    giulia = _giulia_enrollment_id()
    other = _enroll(seeded, system_size=4.0, coordinates=(41.0, 15.0))
    created = _post(client, cicciano, [giulia]).get_json()

    response = client.put(
        lot_url(created["id"]),
        headers=cicciano,
        json={"enrollmentIds": [other], "offersClosingDate": "2099-02-01", "name": "Ignorato"},
    )

    assert response.status_code == 200
    body = response.get_json()
    assert body["message"] == "Lotto aggiornato con successo"
    assert (body["name"], body["memberCount"], body["totalPowerKwp"]) == ("Lotto Centro", 1, 4.0)
    assert (body["latitude"], body["longitude"]) == (41.0, 15.0)
    assert (body["offersClosingDate"], body["enrollmentIds"]) == ("2099-02-01", [other])
    seeded.session.expire_all()
    assert seeded.session.get(Enrollment, giulia).lot_id is None


def test_rf_gco_6_api_update_and_delete_lot_with_offer_give_409(client, seeded, ottaviano):
    lot_id = _lot_id("Lotto 1")
    expected = {
        "error": {
            "code": "CONFLICT",
            "message": "Lotto non modificabile: ha già ricevuto offerte",
            "fields": [],
        }
    }

    updated = client.put(
        lot_url(lot_id), headers=ottaviano, json={"enrollmentIds": [1], "offersClosingDate": FUTURE}
    )
    deleted = client.delete(lot_url(lot_id), headers=ottaviano)

    assert (updated.status_code, updated.get_json()) == (409, expected)
    assert (deleted.status_code, deleted.get_json()) == (409, expected)
    seeded.session.expire_all()
    assert seeded.session.get(Lot, lot_id).member_count == 8


def test_rf_gco_6_api_closed_lot_gives_409(client, ottaviano):
    response = client.delete(lot_url(_lot_id("Lotto 3")), headers=ottaviano)

    assert response.status_code == 409
    assert response.get_json()["error"]["message"] == (
        "Lotto non modificabile: le offerte sono chiuse"
    )


def test_rf_gco_6_api_delete_lot_releases_its_enrollments(client, seeded, cicciano):
    giulia = _giulia_enrollment_id()
    created = _post(client, cicciano, [giulia]).get_json()

    response = client.delete(lot_url(created["id"]), headers=cicciano)

    assert response.status_code == 204
    assert response.get_data() == b""
    seeded.session.expire_all()
    assert seeded.session.get(Lot, created["id"]) is None
    assert seeded.session.get(Enrollment, giulia).lot_id is None


@pytest.mark.parametrize("method", ["put", "delete"])
def test_rf_gco_6_api_foreign_or_unknown_lot_gives_403(client, cicciano, method):
    body = {"enrollmentIds": [1], "offersClosingDate": FUTURE}
    for lot_id in (_lot_id("Lotto 2"), 999999):
        response = getattr(client, method)(lot_url(lot_id), headers=cicciano, json=body)

        assert response.status_code == 403
        assert response.get_json()["error"]["message"] == "Lotto non disponibile per il tuo Comune"


def test_rf_gco_6_api_citizen_token_gives_403(client, seeded):
    headers = login(client, "giulia@example.com")
    lot_id = _lot_id("Lotto 2")

    responses = [
        client.get(lots_url(), headers=headers),
        client.post(lots_url(), headers=headers, json={}),
        client.put(lot_url(lot_id), headers=headers, json={}),
        client.delete(lot_url(lot_id), headers=headers),
    ]

    assert [response.status_code for response in responses] == [403] * 4
    assert {response.get_json()["error"]["code"] for response in responses} == {"FORBIDDEN"}


def test_rf_gco_6_api_without_token_gives_401(client, seeded):
    response = client.get(lots_url())

    assert response.status_code == 401


def test_rf_gco_6_api_database_error_gives_503(client, seeded, cicciano):
    path = lots_url()
    error = OperationalError("SELECT", {}, Exception("server closed the connection"))

    with patch.object(seeded.session, "scalar", side_effect=error):
        response = client.get(path, headers=cicciano)

    assert response.status_code == 503
    assert response.get_json()["error"]["code"] == "DATABASE_CONNECTION_ERROR"


def test_rf_gco_6_api_offer_arrived_after_the_pre_check_gives_409(client, seeded, cicciano):
    giulia = _giulia_enrollment_id()
    other = _enroll(seeded)
    created = _post(client, cicciano, [giulia]).get_json()
    installer = Installer.query.filter_by(vat_number="07345120631").one()
    seeded.session.add(
        Offer(
            price_per_kwp=1400.0,
            warranty_years=10,
            installation_days=30,
            status=OfferStatus.SUBMITTED,
            lot_id=created["id"],
            installer=installer,
        )
    )
    seeded.session.commit()
    body = {"enrollmentIds": [other], "offersClosingDate": "2099-02-01"}

    # The controller's pre-check does not see the offer, as if it arrived just after it.
    with patch.object(InstallerController, "lot_has_offers", return_value=False):
        updated = client.put(lot_url(created["id"]), headers=cicciano, json=body)
        deleted = client.delete(lot_url(created["id"]), headers=cicciano)

    expected = {
        "error": {
            "code": "CONFLICT",
            "message": "Lotto non modificabile: ha già ricevuto offerte",
            "fields": [],
        }
    }
    assert (updated.status_code, updated.get_json()) == (409, expected)
    assert (deleted.status_code, deleted.get_json()) == (409, expected)
    seeded.session.expire_all()
    lot = seeded.session.get(Lot, created["id"])
    assert (lot.member_count, lot.offers_closing_date) == (1, datetime.date(2099, 1, 20))
    assert seeded.session.get(Enrollment, giulia).lot_id == created["id"]
    assert seeded.session.get(Enrollment, other).lot_id is None
