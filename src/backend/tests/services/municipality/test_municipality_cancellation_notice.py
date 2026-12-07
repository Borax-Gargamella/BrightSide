"""Issue #75: e-mail to the members of a cancelled campaign (RF_GCO_3), seed data (SQLite).

"Cicciano Solare" of Cicciano is open with ten active members: Giulia ("giulia@example.com",
the latest) and "aderente27@example.com" to "aderente35@example.com". "Nola Energia 2027" of
Nola is scheduled and has no members. Today is fixed at 2 December 2026. No test reaches Brevo:
`requests.post` is always mocked, and the key and the sender are fake values.
"""

import datetime
import logging

import pytest
from sqlalchemy import select

from dao.municipality_dao import MunicipalityDAO
from errors import DatabaseConnectionError, ExternalServiceError
from external.email_client import EmailClient
from external.email_client_interface import EmailClientInterface
from models import Campaign, CampaignStatus, Municipality
from seed import seed_database
from services.citizen.citizen_controller import CitizenController
from services.municipality.municipality_controller import (
    NOTIFICATION_NO_MEMBERS,
    NOTIFICATION_NOT_SENT,
    NOTIFICATION_SENT,
    MunicipalityController,
)
from services.region.region_controller import RegionController

TODAY = datetime.date(2026, 12, 2)
API_KEY = "fake-brevo-key"
SENDER = "mittente@example.com"
CICCIANO_MEMBERS = ["giulia@example.com"] + [
    f"aderente{number}@example.com" for number in range(27, 36)
]


@pytest.fixture(autouse=True)
def no_real_emails(monkeypatch, mocker):
    """No real e-mail from a local `.env`: no Brevo key nor sender, and no HTTP call."""
    monkeypatch.delenv("EMAIL_API_KEY", raising=False)
    monkeypatch.delenv("EMAIL_SENDER", raising=False)
    return mocker.patch("external.email_client.requests.post")


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def email_client(mocker):
    return mocker.Mock(spec=EmailClientInterface)


@pytest.fixture
def controller(seeded, email_client):
    return MunicipalityController(
        MunicipalityDAO(),
        RegionController.default(),
        clock=lambda: TODAY,
        email_client=email_client,
    )


def _municipality_id(database, name):
    return database.session.query(Municipality).filter_by(name=name).one().id


def _campaign(database, name):
    database.session.expire_all()
    return database.session.query(Campaign).filter_by(name=name).one()


def _stored_status(database, campaign_id):
    return database.session.execute(
        select(Campaign.status).where(Campaign.id == campaign_id)
    ).scalar_one()


def _cancel(database, controller, campaign_name, municipality_name):
    campaign = _campaign(database, campaign_name)
    return controller.cancel_campaign(_municipality_id(database, municipality_name), campaign.id)


def _payload_emails(payload):
    return [version["to"][0]["email"] for version in payload["messageVersions"]]


def test_rf_gco_3_cancellation_emails_come_from_the_citizen_controller(
    seeded, controller, email_client, mocker
):
    member_emails = mocker.spy(CitizenController, "list_campaign_member_emails")
    campaign_id = _campaign(seeded, "Cicciano Solare").id

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_SENT
    member_emails.assert_called_once_with(controller.citizen_controller, campaign_id)
    email_client.send.assert_called_once()
    recipients, subject, text = email_client.send.call_args.args
    assert recipients == member_emails.spy_return
    assert sorted(recipients) == sorted(CICCIANO_MEMBERS)
    assert recipients[0] == "giulia@example.com"
    assert subject == "Campagna Cicciano Solare annullata"
    assert "Il Comune di Cicciano ha annullato" in text
    assert "«Cicciano Solare»" in text
    assert "@" not in text


def test_rf_gco_3_cancellation_sends_one_message_per_member_through_brevo(
    seeded, monkeypatch, no_real_emails, mocker
):
    monkeypatch.setenv("EMAIL_API_KEY", API_KEY)
    monkeypatch.setenv("EMAIL_SENDER", SENDER)
    no_real_emails.return_value = mocker.Mock(status_code=201)
    controller = MunicipalityController(
        MunicipalityDAO(), RegionController.default(), clock=lambda: TODAY
    )

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_SENT
    assert isinstance(controller.email_client, EmailClient)
    no_real_emails.assert_called_once()
    payload = no_real_emails.call_args.kwargs["json"]
    assert [version["to"] for version in payload["messageVersions"]] == [
        [{"email": email}] for email in _payload_emails(payload)
    ]
    assert sorted(_payload_emails(payload)) == sorted(CICCIANO_MEMBERS)
    assert payload["subject"] == "Campagna Cicciano Solare annullata"
    assert "to" not in payload


def test_rf_gco_3_cancellation_no_members_sends_nothing(seeded, controller, email_client):
    result = _cancel(seeded, controller, "Nola Energia 2027", "Nola")

    assert result["notification"] == NOTIFICATION_NO_MEMBERS
    assert result["status"] == "CANCELLED"
    email_client.send.assert_not_called()


def test_rf_gco_3_cancellation_email_service_down_keeps_the_campaign_cancelled(
    seeded, controller, email_client
):
    email_client.send.side_effect = ExternalServiceError("email")
    campaign_id = _campaign(seeded, "Cicciano Solare").id

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_NOT_SENT
    assert result["status"] == "CANCELLED"
    email_client.send.assert_called_once()
    assert _stored_status(seeded, campaign_id) is CampaignStatus.CANCELLED


@pytest.mark.parametrize("status_code", [401, 500])
def test_rf_gco_3_cancellation_brevo_error_gives_not_sent(
    seeded, monkeypatch, no_real_emails, mocker, status_code
):
    monkeypatch.setenv("EMAIL_API_KEY", API_KEY)
    monkeypatch.setenv("EMAIL_SENDER", SENDER)
    no_real_emails.return_value = mocker.Mock(status_code=status_code)
    controller = MunicipalityController(
        MunicipalityDAO(), RegionController.default(), clock=lambda: TODAY
    )
    campaign_id = _campaign(seeded, "Cicciano Solare").id

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_NOT_SENT
    assert _stored_status(seeded, campaign_id) is CampaignStatus.CANCELLED


def test_rf_gco_3_cancellation_without_settings_gives_not_sent(seeded, no_real_emails):
    controller = MunicipalityController(
        MunicipalityDAO(), RegionController.default(), clock=lambda: TODAY
    )

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_NOT_SENT
    no_real_emails.assert_not_called()


def test_rf_gco_3_cancellation_unreadable_member_emails_give_not_sent(
    seeded, controller, email_client, mocker
):
    mocker.patch.object(
        CitizenController,
        "list_campaign_member_emails",
        side_effect=DatabaseConnectionError(),
    )
    campaign_id = _campaign(seeded, "Cicciano Solare").id

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_NOT_SENT
    email_client.send.assert_not_called()
    assert _stored_status(seeded, campaign_id) is CampaignStatus.CANCELLED


def test_rf_gco_3_cancellation_text_without_the_municipality(
    seeded, controller, email_client, mocker
):
    mocker.patch.object(controller.region_controller, "get_municipality", return_value=None)

    result = _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert result["notification"] == NOTIFICATION_SENT
    text = email_client.send.call_args.args[2]
    assert text.startswith("Gentile aderente,\n\nIl Comune ha annullato")
    assert "«Cicciano Solare» (dal 01/11/2026 al 31/01/2027)" in text


@pytest.mark.parametrize("outcome", ["sent", "service-down", "unreadable"])
def test_rf_gco_3_cancellation_logs_only_the_campaign_and_the_count(
    seeded, controller, email_client, mocker, caplog, outcome
):
    if outcome == "service-down":
        email_client.send.side_effect = ExternalServiceError("email")
    elif outcome == "unreadable":
        mocker.patch.object(
            CitizenController,
            "list_campaign_member_emails",
            side_effect=DatabaseConnectionError(),
        )
    caplog.set_level(logging.DEBUG, logger="services.municipality.municipality_controller")
    campaign_id = _campaign(seeded, "Cicciano Solare").id

    _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    notices = [
        record.getMessage()
        for record in caplog.records
        if record.name == "services.municipality.municipality_controller"
    ]
    assert notices
    assert all(message.startswith(f"Campaign {campaign_id} ") for message in notices)
    for secret in [*CICCIANO_MEMBERS, "Cicciano Solare", "Gentile"]:
        assert secret not in caplog.text
