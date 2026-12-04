"""Issue #47: offer endpoints of the installer (UC_GI_2, RF_GI_2) on the seed data.

Today is 10/03/2027 at 11:00 in Rome, as in docs/spec/test/cp_UC_GI_2.md.
"""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy import func, select

from dao.installer_dao import InstallerDAO
from errors import DataPersistenceError
from models import Campaign, Lot, LotStatus, Offer, OfferStatus
from seed import SEED_PASSWORD, seed_database
from services.installer.installer_controller import InstallerController
from services.installer.offer_submission_service import (
    ALREADY_SUBMITTED_MESSAGE,
    NO_OFFER_MESSAGE,
    SAVE_FAILED_MESSAGE,
    SUBMITTED_MESSAGE,
    UPDATED_MESSAGE,
    WITHDRAWN_MESSAGE,
)
from services.installer.offer_validator import DEADLINE_PASSED_MESSAGE
from services.municipality.clock import ROME

VESUVIANA = "vesuviana@example.com"
SOLESUD = "solesud@example.com"
BODY = {"pricePerKwp": 1400, "warrantyYears": 10, "installationDays": 30}


class Clock:
    """The current time of the endpoints; a test changes `now`."""

    now = datetime.datetime(2027, 3, 10, 11, 0, tzinfo=ROME)


@pytest.fixture
def clock():
    clock = Clock()
    with patch(
        "controllers.installer_api.installer_controller",
        lambda: InstallerController.default(lambda: clock.now.date(), lambda: clock.now),
    ):
        yield clock


@pytest.fixture
def seeded(database, clock):
    seed_database()
    return database


def login(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


@pytest.fixture
def vesuviana(client, seeded):
    return login(client, VESUVIANA)


def offer_path(name):
    return f"/api/installer/lots/{Lot.query.filter_by(name=name).one().id}/offer"


def offers(database):
    return database.session.scalar(select(func.count()).select_from(Offer))


def test_rf_gi_2_open_the_form_of_a_lot(client, vesuviana):
    response = client.get(offer_path("Lotto 2"), headers=vesuviana)

    assert response.status_code == 200
    assert response.get_json() == {
        "lot": {
            "id": Lot.query.filter_by(name="Lotto 2").one().id,
            "name": "Lotto 2",
            "campaign": "Ottaviano Solare 2027",
            "municipality": "Ottaviano",
            "memberCount": 12,
            "totalPowerKwp": 54.0,
            "packages": ["Solo impianto", "Impianto + batteria"],
            "offersClosingDate": "2027-03-20",
        },
        "alreadySubmitted": False,
        "offer": None,
        "message": None,
    }


def test_tc_gi_2_1_deadline_passed(client, vesuviana, clock):
    clock.now = datetime.datetime(2027, 3, 21, 9, 0, tzinfo=ROME)

    response = client.get(offer_path("Lotto 2"), headers=vesuviana)

    assert response.status_code == 409
    assert response.get_json()["error"]["message"] == DEADLINE_PASSED_MESSAGE


def test_tc_gi_2_2_lot_closed_by_the_municipality(client, vesuviana, seeded):
    response = client.get(offer_path("Lotto 3"), headers=vesuviana)

    assert response.status_code == 409
    assert response.get_json()["error"]["message"] == DEADLINE_PASSED_MESSAGE
    assert client.post(offer_path("Lotto 3"), json=BODY, headers=vesuviana).status_code == 409
    assert offers(seeded) == 1


def test_tc_gi_2_14_and_tc_gi_2_3_submit_then_open_again(client, vesuviana, seeded):
    response = client.post(offer_path("Lotto 2"), json=BODY, headers=vesuviana)

    assert response.status_code == 201
    result = response.get_json()
    assert result["message"] == SUBMITTED_MESSAGE
    assert result["offer"] == {
        "id": result["offer"]["id"],
        "lotId": Lot.query.filter_by(name="Lotto 2").one().id,
        "pricePerKwp": 1400.0,
        "warrantyYears": 10,
        "installationDays": 30,
        "status": "SUBMITTED",
    }
    assert offers(seeded) == 2

    opened = client.get(offer_path("Lotto 2"), headers=vesuviana).get_json()
    assert opened["alreadySubmitted"] is True
    assert opened["message"] == ALREADY_SUBMITTED_MESSAGE
    assert opened["offer"] == result["offer"]
    again = client.post(offer_path("Lotto 2"), json=BODY, headers=vesuviana)
    assert again.status_code == 409
    assert again.get_json()["error"]["message"] == ALREADY_SUBMITTED_MESSAGE
    assert offers(seeded) == 2


def test_tc_gi_2_4_to_10_invalid_fields_in_camel_case(client, vesuviana, seeded):
    body = {"pricePerKwp": "mille", "warrantyYears": 0}

    response = client.post(offer_path("Lotto 2"), json=body, headers=vesuviana)

    assert response.status_code == 400
    assert response.get_json()["error"]["fields"] == [
        "pricePerKwp",
        "warrantyYears",
        "installationDays",
    ]
    assert client.post(offer_path("Lotto 2"), headers=vesuviana).status_code == 400
    assert offers(seeded) == 1


def test_tc_gi_2_11_deadline_passed_while_filling_in(client, vesuviana, seeded, clock):
    clock.now = datetime.datetime(2027, 3, 20, 23, 50, tzinfo=ROME)
    assert client.get(offer_path("Lotto 2"), headers=vesuviana).status_code == 200
    clock.now = datetime.datetime(2027, 3, 21, 0, 5, tzinfo=ROME)

    response = client.post(offer_path("Lotto 2"), json=BODY, headers=vesuviana)

    assert response.status_code == 409
    assert response.get_json()["error"]["message"] == DEADLINE_PASSED_MESSAGE
    assert offers(seeded) == 1


def test_tc_gi_2_13_save_failed(client, vesuviana, seeded):
    with patch.object(InstallerDAO, "save_offer", side_effect=DataPersistenceError()):
        response = client.post(offer_path("Lotto 2"), json=BODY, headers=vesuviana)

    assert response.status_code == 500
    assert response.get_json()["error"]["message"] == SAVE_FAILED_MESSAGE
    assert offers(seeded) == 1


def test_rf_gi_2_lot_outside_the_area_or_unknown(client, vesuviana, seeded):
    battipaglia = Lot(
        name="Lotto Battipaglia",
        member_count=5,
        total_power_kwp=20.0,
        latitude=40.6086,
        longitude=14.9806,
        status=LotStatus.OPEN,
        offers_closing_date=datetime.date(2027, 3, 20),
        campaign=Campaign.query.filter_by(name="Battipaglia Sole").one(),
    )
    seeded.session.add(battipaglia)
    seeded.session.commit()

    for path in (offer_path("Lotto Battipaglia"), "/api/installer/lots/99999/offer"):
        assert client.get(path, headers=vesuviana).status_code == 403
        assert client.post(path, json=BODY, headers=vesuviana).status_code == 403
    assert offers(seeded) == 1


def test_rf_gi_2_edit_withdraw_and_submit_again(client, vesuviana, seeded):
    path = offer_path("Lotto 2")
    submitted = client.post(path, json=BODY, headers=vesuviana).get_json()["offer"]

    changed = client.put(path, json=BODY | {"pricePerKwp": 1350.5}, headers=vesuviana)
    assert changed.status_code == 200
    assert changed.get_json()["message"] == UPDATED_MESSAGE
    assert changed.get_json()["offer"]["pricePerKwp"] == 1350.5

    withdrawn = client.delete(path, headers=vesuviana)
    assert withdrawn.status_code == 200
    assert withdrawn.get_json()["message"] == WITHDRAWN_MESSAGE
    assert withdrawn.get_json()["offer"]["status"] == "WITHDRAWN"
    assert client.get(path, headers=vesuviana).get_json()["alreadySubmitted"] is False
    assert client.put(path, json=BODY, headers=vesuviana).status_code == 409
    assert client.delete(path, headers=vesuviana).status_code == 409

    again = client.post(path, json=BODY, headers=vesuviana)
    assert again.status_code == 201
    assert again.get_json()["offer"]["id"] == submitted["id"]
    assert offers(seeded) == 2


def test_rf_gi_2_edit_or_withdraw_after_the_deadline(client, vesuviana, seeded, clock):
    path = offer_path("Lotto 2")
    client.post(path, json=BODY, headers=vesuviana)
    clock.now = datetime.datetime(2027, 3, 21, 0, 5, tzinfo=ROME)

    assert client.put(path, json=BODY | {"pricePerKwp": 900}, headers=vesuviana).status_code == 409
    assert client.delete(path, headers=vesuviana).status_code == 409

    seeded.session.expire_all()
    offer = Offer.query.filter_by(lot_id=Lot.query.filter_by(name="Lotto 2").one().id).one()
    assert (offer.price_per_kwp, offer.status) == (1400.0, OfferStatus.SUBMITTED)


def test_rf_gi_2_offer_of_another_installer_is_not_seen_or_changed(client, vesuviana, seeded):
    path = offer_path("Lotto 1")

    opened = client.get(path, headers=vesuviana).get_json()
    assert (opened["alreadySubmitted"], opened["offer"]) == (False, None)
    edit = client.put(path, json=BODY, headers=vesuviana)
    assert edit.status_code == 409
    assert edit.get_json()["error"]["message"] == NO_OFFER_MESSAGE
    wrong_edit = client.put(path, json=BODY | {"warrantyYears": 0}, headers=vesuviana)
    assert wrong_edit.status_code == 409
    assert client.delete(path, headers=vesuviana).status_code == 409

    seeded.session.expire_all()
    solesud = Offer.query.one()
    assert (solesud.price_per_kwp, solesud.status) == (1450.0, OfferStatus.SUBMITTED)
    assert client.get(path, headers=login(client, SOLESUD)).get_json()["alreadySubmitted"]


def test_rf_gi_2_offer_endpoints_need_an_installer_token(client, seeded):
    path = offer_path("Lotto 2")
    citizen = login(client, "giulia@example.com")

    for method in ("get", "post", "put", "delete"):
        call = getattr(client, method)
        assert call(path, json=BODY).status_code == 401
        assert call(path, json=BODY, headers=citizen).status_code == 403
    assert offers(seeded) == 1


def test_rf_gi_2_offers_are_not_returned_to_citizens_or_municipalities(app, client, seeded):
    """The prices of the offers stay with the installer (UC_GI_2 note)."""
    tokens = {
        "/api/citizen/": login(client, "giulia@example.com"),
        "/api/municipality/": login(client, "comune.ottaviano@example.com"),
    }
    checked = 0
    for rule in app.url_map.iter_rules():
        prefix = next((p for p in tokens if rule.rule.startswith(p)), None)
        if prefix is None or "GET" not in rule.methods or rule.arguments:
            continue
        response = client.get(rule.rule, headers=tokens[prefix])
        checked += 1
        assert "pricePerKwp" not in response.get_data(as_text=True), rule.rule
        assert "1450" not in response.get_data(as_text=True), rule.rule
    assert checked > 0
