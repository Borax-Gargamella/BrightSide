"""Issue #75: campaign cancellation of `MunicipalityController` (RF_GCO_3, SCD_GCO_1).

The flows use the seed data (SQLite): "Nola Energia 2027" of Nola is scheduled, "Cicciano
Solare" of Cicciano is open, "Ottaviano Solare 2027" of Ottaviano is open with three lots,
their enrollments and an offer. Today is fixed at 2 December 2026.
"""

import datetime

import pytest
from sqlalchemy import select, update

from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import CAMPAIGN_NOT_EDITABLE_MESSAGE
from errors import ConflictError, DataPersistenceError, ForbiddenError
from models import Campaign, CampaignStatus, Enrollment, Lot, Municipality, Offer
from seed import seed_database
from services.municipality.campaign_creation_service import SAVE_ERROR_MESSAGE
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_CANCELLABLE_MESSAGE,
    CAMPAIGN_NOT_OWNED_MESSAGE,
    CANCELLATION_MESSAGE,
    NOTIFICATION_NO_MEMBERS,
    NOTIFICATION_NOT_SENT,
    MunicipalityController,
)
from services.region.region_controller import RegionController

TODAY = datetime.date(2026, 12, 2)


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
def controller(seeded):
    return MunicipalityController(
        MunicipalityDAO(), RegionController.default(), clock=lambda: TODAY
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


def _set(database, name, **values):
    """Change a campaign in the database, as another request or an earlier day would."""
    database.session.execute(
        update(Campaign)
        .where(Campaign.name == name)
        .values(**values)
        .execution_options(synchronize_session=False)
    )
    database.session.commit()


def _cancel(database, controller, campaign_name, municipality_name):
    campaign = _campaign(database, campaign_name)
    return controller.cancel_campaign(_municipality_id(database, municipality_name), campaign.id)


@pytest.mark.parametrize(
    ("campaign_name", "municipality_name", "before", "notification"),
    [
        # Since part 3 a campaign without members gives NO_MEMBERS (Nola has none).
        ("Nola Energia 2027", "Nola", CampaignStatus.SCHEDULED, NOTIFICATION_NO_MEMBERS),
        ("Cicciano Solare", "Cicciano", CampaignStatus.OPEN, NOTIFICATION_NOT_SENT),
    ],
    ids=["scheduled", "open"],
)
def test_rf_gco_3_cancel_scheduled_or_open_campaign(
    seeded, controller, campaign_name, municipality_name, before, notification
):
    assert _campaign(seeded, campaign_name).status is before

    result = _cancel(seeded, controller, campaign_name, municipality_name)

    campaign = _campaign(seeded, campaign_name)
    assert result == {
        "campaign_id": campaign.id,
        "status": "CANCELLED",
        "notification": notification,
        "message": CANCELLATION_MESSAGE,
    }
    assert campaign.status is CampaignStatus.CANCELLED


@pytest.mark.parametrize("status", [CampaignStatus.CLOSED, CampaignStatus.CANCELLED])
def test_rf_gco_3_cancel_closed_or_cancelled_campaign_is_refused(seeded, controller, status):
    _set(seeded, "Cicciano Solare", status=status)

    with pytest.raises(ConflictError) as raised:
        _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert raised.value.message == CAMPAIGN_NOT_CANCELLABLE_MESSAGE
    assert _campaign(seeded, "Cicciano Solare").status is status


def test_rf_gco_3_expired_campaign_cannot_be_cancelled(seeded, controller, mocker):
    # The status update failed: the stored status is still OPEN after the closing date.
    mocker.patch.object(
        controller.status_manager, "update_statuses", side_effect=DataPersistenceError()
    )
    _set(seeded, "Cicciano Solare", closing_date=datetime.date(2026, 11, 30))

    with pytest.raises(ConflictError) as raised:
        _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert raised.value.message == CAMPAIGN_NOT_CANCELLABLE_MESSAGE
    assert _campaign(seeded, "Cicciano Solare").status is CampaignStatus.OPEN


def test_rf_gco_3_campaign_of_another_municipality_is_forbidden(seeded, controller):
    with pytest.raises(ForbiddenError) as raised:
        _cancel(seeded, controller, "Cicciano Solare", "Ottaviano")

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE
    assert _campaign(seeded, "Cicciano Solare").status is CampaignStatus.OPEN


def test_rf_gco_3_unknown_campaign_is_forbidden(seeded, controller):
    with pytest.raises(ForbiddenError) as raised:
        controller.cancel_campaign(_municipality_id(seeded, "Cicciano"), 999999)

    assert raised.value.message == CAMPAIGN_NOT_OWNED_MESSAGE


def test_rf_gco_3_cancellation_keeps_lots_and_enrollments(seeded, controller):
    campaign_id = _campaign(seeded, "Ottaviano Solare 2027").id

    def snapshot():
        seeded.session.expire_all()
        lots = seeded.session.scalars(
            select(Lot).where(Lot.campaign_id == campaign_id).order_by(Lot.id)
        ).all()
        lot_ids = [lot.id for lot in lots]
        enrollments = seeded.session.scalars(
            select(Enrollment).where(Enrollment.campaign_id == campaign_id).order_by(Enrollment.id)
        ).all()
        offers = seeded.session.scalars(
            select(Offer).where(Offer.lot_id.in_(lot_ids)).order_by(Offer.id)
        ).all()
        return (
            [(lot.id, lot.status, lot.member_count) for lot in lots],
            [(item.id, item.status, item.lot_id) for item in enrollments],
            [(offer.id, offer.status, offer.lot_id) for offer in offers],
        )

    before = snapshot()
    assert before[0] and before[1] and before[2]

    _cancel(seeded, controller, "Ottaviano Solare 2027", "Ottaviano")

    assert _stored_status(seeded, campaign_id) is CampaignStatus.CANCELLED
    assert snapshot() == before


def test_rf_gco_3_campaign_cancelled_meanwhile_is_refused(seeded, controller, mocker):
    campaign_id = _campaign(seeded, "Cicciano Solare").id
    read = controller.dao.get_campaign

    def read_then_closed_elsewhere(identifier):
        campaign = read(identifier)
        # Another request closes the campaign after this one has read it.
        seeded.session.execute(
            update(Campaign)
            .where(Campaign.id == identifier)
            .values(status=CampaignStatus.CLOSED)
            .execution_options(synchronize_session=False)
        )
        return campaign

    mocker.patch.object(controller.dao, "get_campaign", side_effect=read_then_closed_elsewhere)
    notify = mocker.spy(controller, "notify_cancellation")

    with pytest.raises(ConflictError) as raised:
        _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert raised.value.message == CAMPAIGN_NOT_CANCELLABLE_MESSAGE
    assert raised.value.__cause__.message == CAMPAIGN_NOT_EDITABLE_MESSAGE
    notify.assert_not_called()
    # In the test both writes share one session: the refusal rolls them back together.
    assert _stored_status(seeded, campaign_id) is CampaignStatus.OPEN


def test_rf_gco_3_notify_cancellation_runs_once_after_the_save_and_never_on_a_refusal(
    seeded, controller, mocker
):
    seen = []

    def notify(campaign):
        seen.append((campaign.id, _stored_status(seeded, campaign.id)))
        return NOTIFICATION_NOT_SENT

    notify_cancellation = mocker.patch.object(controller, "notify_cancellation", side_effect=notify)
    campaign_id = _campaign(seeded, "Cicciano Solare").id

    _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert seen == [(campaign_id, CampaignStatus.CANCELLED)]
    with pytest.raises(ConflictError):
        _cancel(seeded, controller, "Cicciano Solare", "Cicciano")
    with pytest.raises(ForbiddenError):
        _cancel(seeded, controller, "Nola Energia 2027", "Cicciano")
    assert notify_cancellation.call_count == 1


def test_rf_gco_3_notify_cancellation_without_settings_gives_not_sent(seeded, controller, caplog):
    campaign = _campaign(seeded, "Cicciano Solare")

    with caplog.at_level("INFO"):
        assert controller.notify_cancellation(campaign) == NOTIFICATION_NOT_SENT

    assert (
        f"Campaign {campaign.id} cancelled: members not notified, e-mail failed (10 members)"
        in caplog.text
    )


def test_rf_gco_3_database_error_gives_the_save_message(seeded, controller, mocker):
    mocker.patch.object(controller.dao, "update_campaign", side_effect=DataPersistenceError())
    notify = mocker.spy(controller, "notify_cancellation")

    with pytest.raises(DataPersistenceError) as raised:
        _cancel(seeded, controller, "Cicciano Solare", "Cicciano")

    assert raised.value.message == SAVE_ERROR_MESSAGE
    notify.assert_not_called()
