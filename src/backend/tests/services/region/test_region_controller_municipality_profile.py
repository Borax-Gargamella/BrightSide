"""Issue #74: `RegionController` changes the profile of a municipality (RF_GR_1, RF_GU_3)."""

from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash

from dao.region_dao import RegionDAO
from dao.user_dao import UserDAO
from errors import ConflictError, DataPersistenceError, ForbiddenError, InvalidDataError
from models import Credentials, Municipality, Region, Role
from seed import SEED_PASSWORD, seed_database
from services.region.region_controller import (
    DUPLICATE_MUNICIPALITY_EMAIL_MESSAGE,
    DUPLICATE_MUNICIPALITY_MESSAGE,
    INVALID_MUNICIPALITY_FIELDS_MESSAGE,
    MUNICIPALITY_EMAIL_FORMAT_MESSAGE,
    MUNICIPALITY_NAME_MISSING_MESSAGE,
    MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    MUNICIPALITY_UPDATED_MESSAGE,
    PROVINCE_MISSING_MESSAGE,
    RegionController,
)
from services.user.user_controller import UserController

CICCIANO_EMAIL = "comune.cicciano@example.com"
NEW_EMAIL = "protocollo.cicciano@pec.it"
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


def saved_municipality(session, municipality_id):
    session.expire_all()
    municipality = session.get(Municipality, municipality_id)
    return (
        municipality.name,
        municipality.province,
        municipality.email,
        municipality.credentials.username,
    )


CICCIANO_BEFORE = ("Cicciano", "NA", CICCIANO_EMAIL, CICCIANO_EMAIL)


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


def refused_write(session):
    """Fake `update_municipality` that fails as the real one does: rolled back, then raised."""

    def update_municipality(municipality):
        session.rollback()
        raise DataPersistenceError()

    return update_municipality


def test_rf_gr_1_update_municipality_saves_the_cleaned_fields(
    controller, seeded, campania, cicciano
):
    counts = Municipality.query.count(), Credentials.query.count()

    result = controller.update_municipality(
        campania, cicciano, "  Cicciano Nuova ", " sa ", "  Protocollo.Cicciano@PEC.it "
    )

    assert result == {
        "id": cicciano,
        "name": "Cicciano Nuova",
        "province": "SA",
        "email": NEW_EMAIL,
        "message": MUNICIPALITY_UPDATED_MESSAGE,
    }
    assert saved_municipality(seeded.session, cicciano) == (
        "Cicciano Nuova",
        "SA",
        NEW_EMAIL,
        NEW_EMAIL,
    )
    assert (Municipality.query.count(), Credentials.query.count()) == counts


def test_rf_gu_3_new_pec_changes_the_username_and_keeps_the_password(
    controller, seeded, campania, cicciano
):
    with patch.object(
        controller.user_controller,
        "change_username",
        wraps=controller.user_controller.change_username,
    ) as change_username:
        controller.update_municipality(campania, cicciano, "Cicciano", "NA", NEW_EMAIL)

    change_username.assert_called_once()
    assert change_username.call_args.args[1] == NEW_EMAIL
    seeded.session.expire_all()
    credentials = seeded.session.get(Municipality, cicciano).credentials
    assert credentials.username == NEW_EMAIL
    assert check_password_hash(credentials.password_hash, SEED_PASSWORD)


def test_rf_gr_1_unchanged_pec_is_not_checked_and_keeps_the_username(
    controller, seeded, campania, cicciano
):
    with (
        patch.object(
            controller.user_controller, "username_exists", return_value=True
        ) as username_exists,
        patch.object(controller.user_controller, "change_username") as change_username,
    ):
        controller.update_municipality(
            campania, cicciano, "Cicciano Nuova", "NA", "Comune.Cicciano@Example.com"
        )

    username_exists.assert_not_called()
    change_username.assert_not_called()
    assert saved_municipality(seeded.session, cicciano) == (
        "Cicciano Nuova",
        "NA",
        CICCIANO_EMAIL,
        CICCIANO_EMAIL,
    )


@pytest.mark.parametrize("name", ["Cicciano", "CICCIANO", "cicciano"])
def test_rf_gr_1_own_name_and_province_are_not_a_conflict(
    controller, seeded, campania, cicciano, name
):
    with patch.object(controller.dao, "municipality_exists", return_value=True) as exists:
        result = controller.update_municipality(campania, cicciano, name, "na", NEW_EMAIL)

    exists.assert_not_called()
    assert (result["name"], result["province"]) == (name, "NA")
    assert saved_municipality(seeded.session, cicciano)[:2] == (name, "NA")


@pytest.mark.parametrize("name", ["Ottaviano", "ottaviano"])
def test_rf_gr_1_name_and_province_of_another_municipality_are_a_conflict(
    controller, seeded, campania, cicciano, name
):
    with pytest.raises(ConflictError) as error:
        controller.update_municipality(campania, cicciano, name, "NA", CICCIANO_EMAIL)

    assert error.value.fields == ["name", "province"]
    assert error.value.message == DUPLICATE_MUNICIPALITY_MESSAGE
    assert saved_municipality(seeded.session, cicciano) == CICCIANO_BEFORE


@pytest.mark.parametrize(
    "email", ["comune.ottaviano@example.com", "Giulia@Example.com", "admin@example.com"]
)
def test_rf_gr_1_pec_already_used_is_a_conflict(controller, seeded, campania, cicciano, email):
    with pytest.raises(ConflictError) as error:
        controller.update_municipality(campania, cicciano, "Cicciano", "NA", email)

    assert error.value.fields == ["email"]
    assert error.value.message == DUPLICATE_MUNICIPALITY_EMAIL_MESSAGE
    assert saved_municipality(seeded.session, cicciano) == CICCIANO_BEFORE


def test_rf_gr_1_municipality_of_another_region_is_forbidden(controller, seeded, campania):
    anzio = anzio_of_lazio(seeded.session)

    with pytest.raises(ForbiddenError) as error:
        controller.update_municipality(campania, anzio, "Anzio Nuova", "NA", NEW_EMAIL)

    assert error.value.message == MUNICIPALITY_NOT_AVAILABLE_MESSAGE
    seeded.session.expire_all()
    anzio_row = seeded.session.get(Municipality, anzio)
    assert (anzio_row.name, anzio_row.email) == ("Anzio", "comune.anzio@pec.it")
    assert anzio_row.credentials.username == "comune.anzio@pec.it"


def test_rf_gr_1_unknown_municipality_is_forbidden_before_the_fields_are_checked(
    controller, campania
):
    with pytest.raises(ForbiddenError) as error:
        controller.update_municipality(campania, UNKNOWN_ID, "", "", "")

    assert error.value.message == MUNICIPALITY_NOT_AVAILABLE_MESSAGE


@pytest.mark.parametrize(
    ("name", "province", "email", "fields", "message"),
    [
        ("  ", "NA", NEW_EMAIL, ["name"], MUNICIPALITY_NAME_MISSING_MESSAGE),
        ("Cicciano", "RM", NEW_EMAIL, ["province"], PROVINCE_MISSING_MESSAGE),
        ("Cicciano", "NA", "cicciano.pec", ["email"], MUNICIPALITY_EMAIL_FORMAT_MESSAGE),
        (None, None, None, ["name", "province", "email"], INVALID_MUNICIPALITY_FIELDS_MESSAGE),
    ],
)
def test_rf_gr_1_missing_or_invalid_field_changes_nothing(
    controller, seeded, campania, cicciano, name, province, email, fields, message
):
    with pytest.raises(InvalidDataError) as error:
        controller.update_municipality(campania, cicciano, name, province, email)

    assert error.value.fields == fields
    assert error.value.message == message
    assert saved_municipality(seeded.session, cicciano) == CICCIANO_BEFORE


def test_rf_gr_1_duplicate_saved_by_another_request_meanwhile_is_a_conflict(
    controller, campania, cicciano
):
    with (
        patch.object(controller.user_controller, "username_exists", side_effect=[False, True]),
        patch.object(controller.dao, "update_municipality", side_effect=DataPersistenceError()),
        pytest.raises(ConflictError) as error,
    ):
        controller.update_municipality(campania, cicciano, "Cicciano", "NA", NEW_EMAIL)

    assert error.value.fields == ["email"]
    assert isinstance(error.value.__cause__, DataPersistenceError)


def test_rf_gr_1_refused_write_that_is_not_a_duplicate_stays_a_persistence_error(
    controller, seeded, campania, cicciano
):
    with (
        patch.object(
            controller.dao, "update_municipality", side_effect=refused_write(seeded.session)
        ),
        pytest.raises(DataPersistenceError),
    ):
        controller.update_municipality(campania, cicciano, "Cicciano Nuova", "NA", NEW_EMAIL)

    assert saved_municipality(seeded.session, cicciano) == CICCIANO_BEFORE
