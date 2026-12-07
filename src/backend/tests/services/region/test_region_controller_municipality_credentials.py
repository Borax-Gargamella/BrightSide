"""Issue #74: `RegionController` gives a municipality new credentials (RF_GR_2, RF_GU_2)."""

import logging

import pytest
from werkzeug.security import check_password_hash

from dao.region_dao import RegionDAO
from dao.user_dao import UserDAO
from errors import ForbiddenError
from models import Credentials, Municipality, Region, Role
from seed import SEED_PASSWORD, seed_database
from services.region.region_controller import (
    MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    NEW_MUNICIPALITY_CREDENTIALS_MESSAGE,
    RegionController,
)
from services.user.user_controller import UserController

CICCIANO_EMAIL = "comune.cicciano@example.com"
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
def cicciano(seeded) -> int:
    return Municipality.query.filter_by(email=CICCIANO_EMAIL).one().id


def saved_credentials(session, municipality_id) -> tuple[str, str]:
    session.expire_all()
    credentials = session.get(Municipality, municipality_id).credentials
    return credentials.username, credentials.password_hash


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


def test_rf_gr_2_regenerated_password_replaces_the_old_one(controller, seeded, campania, cicciano):
    result = controller.regenerate_municipality_credentials(campania, cicciano)

    assert result == {
        "municipality_id": cicciano,
        "username": CICCIANO_EMAIL,
        "password": result["password"],
        "message": NEW_MUNICIPALITY_CREDENTIALS_MESSAGE,
    }
    assert NEW_MUNICIPALITY_CREDENTIALS_MESSAGE == "Nuove credenziali generate"
    assert len(result["password"]) == 12
    username, password_hash = saved_credentials(seeded.session, cicciano)
    assert username == CICCIANO_EMAIL
    assert password_hash != result["password"]
    assert check_password_hash(password_hash, result["password"])
    assert not check_password_hash(password_hash, SEED_PASSWORD)


def test_rf_gr_2_each_regeneration_gives_a_new_password(controller, campania, cicciano):
    first = controller.regenerate_municipality_credentials(campania, cicciano)["password"]
    second = controller.regenerate_municipality_credentials(campania, cicciano)["password"]

    assert first != second


@pytest.mark.parametrize("other", ["another region", "unknown"])
def test_rf_gr_2_municipality_not_of_the_region_is_forbidden(controller, seeded, campania, other):
    municipality_id = anzio_of_lazio(seeded.session) if other == "another region" else UNKNOWN_ID

    with pytest.raises(ForbiddenError) as error:
        controller.regenerate_municipality_credentials(campania, municipality_id)

    assert error.value.message == MUNICIPALITY_NOT_AVAILABLE_MESSAGE
    if other == "another region":
        assert saved_credentials(seeded.session, municipality_id) == ("comune.anzio@pec.it", "hash")


def test_rf_gr_2_regenerated_password_is_never_logged(controller, campania, cicciano, caplog):
    with caplog.at_level(logging.DEBUG):
        result = controller.regenerate_municipality_credentials(campania, cicciano)

    assert result["password"] not in caplog.text
