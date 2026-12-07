"""Issue #74: `RegionController` disables and enables a municipality (RF_GR_3)."""

import pytest

from dao.region_dao import RegionDAO
from dao.user_dao import UserDAO
from errors import ForbiddenError
from models import Campaign, Credentials, Enrollment, Lot, Municipality, Region, Role
from seed import seed_database
from services.region.region_controller import (
    MUNICIPALITY_DISABLED_MESSAGE,
    MUNICIPALITY_ENABLED_MESSAGE,
    MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    RegionController,
)
from services.user.user_controller import UserController

OTTAVIANO_EMAIL = "comune.ottaviano@example.com"
UNKNOWN_ID = 999999


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def controller(seeded):
    return RegionController(RegionDAO(), UserController(UserDAO()))


@pytest.fixture
def campania(seeded) -> int:
    return Region.query.filter_by(name="Regione Campania").one().id


@pytest.fixture
def ottaviano(seeded) -> int:
    return Municipality.query.filter_by(email=OTTAVIANO_EMAIL).one().id


def saved_account(session, municipality_id) -> tuple:
    """Return the flag, the credentials and the profile of the municipality as saved."""
    session.expire_all()
    municipality = session.get(Municipality, municipality_id)
    credentials = municipality.credentials
    return (
        credentials.active,
        credentials.username,
        credentials.password_hash,
        municipality.name,
        municipality.province,
        municipality.email,
    )


def campaign_rows(session) -> tuple:
    session.expire_all()
    return (
        sorted((c.id, c.name, c.status, c.municipality_id) for c in Campaign.query.all()),
        sorted((lot.id, lot.status, lot.campaign_id) for lot in Lot.query.all()),
        sorted((e.id, e.status, e.lot_id) for e in Enrollment.query.all()),
    )


def anzio_of_lazio(session) -> int:
    """Add "Regione Lazio" with the municipality "Anzio" and return the id of Anzio."""
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(
            username="regione.lazio@example.com", password_hash="hash", role=Role.REGION
        ),
    )
    anzio = Municipality(
        name="Anzio",
        province="NA",
        email="comune.anzio@pec.it",
        region=lazio,
        credentials=Credentials(
            username="comune.anzio@pec.it", password_hash="hash", role=Role.MUNICIPALITY
        ),
    )
    session.add_all([lazio, anzio])
    session.commit()
    return anzio.id


def test_rf_gr_3_disable_changes_only_the_flag(controller, seeded, campania, ottaviano):
    before = saved_account(seeded.session, ottaviano)
    campaigns = campaign_rows(seeded.session)

    result = controller.disable_municipality(campania, ottaviano)

    assert result == {"id": ottaviano, "active": False, "message": MUNICIPALITY_DISABLED_MESSAGE}
    assert saved_account(seeded.session, ottaviano) == (False, *before[1:])
    assert campaign_rows(seeded.session) == campaigns


def test_rf_gr_3_enable_restores_the_flag_and_both_are_idempotent(
    controller, seeded, campania, ottaviano
):
    before = saved_account(seeded.session, ottaviano)

    controller.disable_municipality(campania, ottaviano)
    assert controller.disable_municipality(campania, ottaviano)["active"] is False
    result = controller.enable_municipality(campania, ottaviano)
    again = controller.enable_municipality(campania, ottaviano)

    assert result == {"id": ottaviano, "active": True, "message": MUNICIPALITY_ENABLED_MESSAGE}
    assert again == result
    assert saved_account(seeded.session, ottaviano) == before


def test_rf_gr_3_list_tells_which_municipalities_are_disabled(
    controller, seeded, campania, ottaviano
):
    controller.disable_municipality(campania, ottaviano)

    listed = controller.list_region_municipalities(campania)

    assert {item["email"]: item["active"] for item in listed} == {
        "comune.battipaglia@example.com": True,
        "comune.cicciano@example.com": True,
        "comune.nola@example.com": True,
        OTTAVIANO_EMAIL: False,
    }


@pytest.mark.parametrize("action", ["disable_municipality", "enable_municipality"])
def test_rf_gr_3_municipality_of_another_region_or_unknown_is_forbidden(
    controller, seeded, campania, action
):
    anzio = anzio_of_lazio(seeded.session)
    before = saved_account(seeded.session, anzio)

    for municipality_id in (anzio, UNKNOWN_ID):
        with pytest.raises(ForbiddenError) as error:
            getattr(controller, action)(campania, municipality_id)
        assert error.value.message == MUNICIPALITY_NOT_AVAILABLE_MESSAGE

    assert saved_account(seeded.session, anzio) == before


def test_rf_gr_3_disabled_municipality_can_still_be_edited_and_get_new_credentials(
    controller, seeded, campania, ottaviano
):
    controller.disable_municipality(campania, ottaviano)
    _, _, old_hash, *_ = saved_account(seeded.session, ottaviano)

    updated = controller.update_municipality(
        campania, ottaviano, "Ottaviano Vesuviano", "NA", "pec.ottaviano@example.com"
    )
    regenerated = controller.regenerate_municipality_credentials(campania, ottaviano)

    assert updated["name"] == "Ottaviano Vesuviano"
    assert updated["email"] == "pec.ottaviano@example.com"
    assert regenerated["username"] == "pec.ottaviano@example.com"
    active, username, password_hash, name, province, email = saved_account(
        seeded.session, ottaviano
    )
    assert active is False
    assert (username, name, province, email) == (
        "pec.ottaviano@example.com",
        "Ottaviano Vesuviano",
        "NA",
        "pec.ottaviano@example.com",
    )
    assert password_hash != old_hash
    credentials = seeded.session.get(
        Credentials, seeded.session.get(Municipality, ottaviano).credentials_id
    )
    assert UserController(UserDAO()).check_password(credentials, regenerated["password"])
