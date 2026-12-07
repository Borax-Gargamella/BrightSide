"""Issue #75: `POST /api/municipality/campaigns/<id>/cancellation` (RF_GCO_3), seed data (SQLite).

"Nola Energia 2027" of Nola is scheduled, "Cicciano Solare" of Cicciano is open and is the
only campaign Giulia (citizen of Cicciano) sees. The date of today is fixed at 2 December
2026 for the municipality and at 3 December 2026 for the citizen, as in
`test_citizen_campaigns_api.py`.
"""

import datetime

import pytest

from controllers import municipality_api
from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from models import Campaign, CampaignStatus
from seed import SEED_PASSWORD, seed_database
from services.citizen.citizen_controller import CitizenController
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_CANCELLABLE_MESSAGE,
    CAMPAIGN_NOT_OWNED_MESSAGE,
    CANCELLATION_MESSAGE,
    MunicipalityController,
)
from services.user.user_controller import UserController

TODAY = datetime.date(2026, 12, 2)
CITIZEN_TODAY = datetime.date(2026, 12, 3)


@pytest.fixture(autouse=True)
def no_real_emails(monkeypatch, mocker):
    """No real e-mail from a local `.env`: no Brevo key nor sender, and no HTTP call."""
    monkeypatch.delenv("EMAIL_API_KEY", raising=False)
    monkeypatch.delenv("EMAIL_SENDER", raising=False)
    return mocker.patch("external.email_client.requests.post")


@pytest.fixture
def seeded(database, monkeypatch, mocker):
    seed_database()
    monkeypatch.setattr(
        municipality_api,
        "municipality_controller",
        lambda: MunicipalityController.default(clock=lambda: TODAY),
    )
    mocker.patch(
        "controllers.citizen_api.citizen_controller",
        lambda: CitizenController(
            CitizenDAO(), UserController(UserDAO()), clock=lambda: CITIZEN_TODAY
        ),
    )
    return database


def login(client, username):
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    return {"Authorization": f"Bearer {response.get_json()['token']}"}


def _campaign(database, name):
    database.session.expire_all()
    return database.session.query(Campaign).filter_by(name=name).one()


def _url(database, name):
    return f"/api/municipality/campaigns/{_campaign(database, name).id}/cancellation"


@pytest.mark.parametrize(
    ("name", "username", "notification"),
    [
        # Since part 3 a campaign without members gives NO_MEMBERS (Nola has none).
        ("Nola Energia 2027", "comune.nola@example.com", "NO_MEMBERS"),
        ("Cicciano Solare", "comune.cicciano@example.com", "NOT_SENT"),
    ],
    ids=["scheduled", "open"],
)
def test_rf_gco_3_api_cancel_campaign_in_camel_case(client, seeded, name, username, notification):
    campaign_id = _campaign(seeded, name).id

    response = client.post(_url(seeded, name), headers=login(client, username))

    assert response.status_code == 200
    assert response.get_json() == {
        "campaignId": campaign_id,
        "status": "CANCELLED",
        "notification": notification,
        "message": CANCELLATION_MESSAGE,
    }
    assert _campaign(seeded, name).status is CampaignStatus.CANCELLED


@pytest.mark.parametrize("status", [CampaignStatus.CLOSED, CampaignStatus.CANCELLED])
def test_rf_gco_3_api_closed_campaign_gives_409(client, seeded, status):
    _campaign(seeded, "Cicciano Solare").status = status
    seeded.session.commit()

    response = client.post(
        _url(seeded, "Cicciano Solare"), headers=login(client, "comune.cicciano@example.com")
    )

    assert response.status_code == 409
    assert response.get_json() == {
        "error": {"code": "CONFLICT", "message": CAMPAIGN_NOT_CANCELLABLE_MESSAGE, "fields": []}
    }
    assert _campaign(seeded, "Cicciano Solare").status is status


@pytest.mark.parametrize("target", ["foreign", "unknown"])
def test_rf_gco_3_api_foreign_or_unknown_campaign_gives_403(client, seeded, target):
    url = (
        _url(seeded, "Cicciano Solare")
        if target == "foreign"
        else "/api/municipality/campaigns/999999/cancellation"
    )

    response = client.post(url, headers=login(client, "comune.ottaviano@example.com"))

    assert response.status_code == 403
    assert response.get_json() == {
        "error": {"code": "FORBIDDEN", "message": CAMPAIGN_NOT_OWNED_MESSAGE, "fields": []}
    }
    assert _campaign(seeded, "Cicciano Solare").status is CampaignStatus.OPEN


def test_rf_gco_3_api_body_is_ignored(client, seeded):
    response = client.post(
        _url(seeded, "Cicciano Solare"),
        json={"campaignId": _campaign(seeded, "Nola Energia 2027").id, "status": "OPEN"},
        headers=login(client, "comune.cicciano@example.com"),
    )

    assert response.status_code == 200
    assert _campaign(seeded, "Cicciano Solare").status is CampaignStatus.CANCELLED
    assert _campaign(seeded, "Nola Energia 2027").status is CampaignStatus.SCHEDULED


def test_rf_gco_3_api_cancelled_campaign_leaves_the_citizen_list(client, seeded):
    giulia = login(client, "giulia@example.com")
    cicciano_id = _campaign(seeded, "Cicciano Solare").id
    listed = client.get("/api/citizen/campaigns", headers=giulia).get_json()
    assert [campaign["id"] for campaign in listed] == [cicciano_id]

    response = client.post(
        _url(seeded, "Cicciano Solare"), headers=login(client, "comune.cicciano@example.com")
    )

    assert response.status_code == 200
    listed = client.get("/api/citizen/campaigns", headers=giulia)
    assert listed.status_code == 200
    assert listed.get_json() == []
    detail = client.get(f"/api/citizen/campaigns/{cicciano_id}", headers=giulia)
    assert detail.status_code == 403


@pytest.mark.parametrize(("status_code", "notification"), [(201, "SENT"), (500, "NOT_SENT")])
def test_rf_gco_3_api_email_outcome_gives_200_sent_or_not_sent(
    client, seeded, monkeypatch, mocker, no_real_emails, status_code, notification
):
    monkeypatch.setenv("EMAIL_API_KEY", "fake-brevo-key")
    monkeypatch.setenv("EMAIL_SENDER", "mittente@example.com")
    no_real_emails.return_value = mocker.Mock(status_code=status_code)

    response = client.post(
        _url(seeded, "Cicciano Solare"), headers=login(client, "comune.cicciano@example.com")
    )

    assert response.status_code == 200
    assert response.get_json()["notification"] == notification
    assert response.get_json()["status"] == "CANCELLED"
    no_real_emails.assert_called_once()
    assert len(no_real_emails.call_args.kwargs["json"]["messageVersions"]) == 10
    assert _campaign(seeded, "Cicciano Solare").status is CampaignStatus.CANCELLED
