"""Issue #38: `AdminController` changes a region and its credentials (RF_GA_2), on the seed data."""

import logging
from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash

from dao.admin_dao import AdminDAO
from dao.user_dao import UserDAO
from errors import (
    ConflictError,
    DatabaseConnectionError,
    DataPersistenceError,
    InvalidDataError,
    NotFoundError,
)
from models import Credentials, Region
from seed import SEED_PASSWORD, seed_database
from services.admin.admin_controller import (
    DUPLICATE_EMAIL_MESSAGE,
    EMAIL_FORMAT_MESSAGE,
    INVALID_FIELDS_MESSAGE,
    NAME_MISSING_MESSAGE,
    NAME_TOO_LONG_MESSAGE,
    NEW_CREDENTIALS_MESSAGE,
    REGION_NOT_FOUND_MESSAGE,
    UPDATED_MESSAGE,
    AdminController,
)
from services.user.user_controller import UserController

CAMPANIA_EMAIL = "regione.campania@example.com"
NEW_NAME = "Regione Campania - Giunta"
NEW_EMAIL = "giunta.campania@example.com"
UNKNOWN_ID = 999999


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def controller(seeded):
    return AdminController(AdminDAO(), UserController(UserDAO()))


@pytest.fixture
def campania(seeded) -> int:
    return Region.query.filter_by(email=CAMPANIA_EMAIL).one().id


def refused_write(session):
    """Fake `save_region` that fails as the real one does: rolled back, then raised."""

    def save_region(region):
        session.rollback()
        raise DataPersistenceError()

    return save_region


def saved_region(session, region_id):
    session.expire_all()
    region = session.get(Region, region_id)
    return region.name, region.email, region.credentials.username


def test_rf_ga_2_update_region_saves_trimmed_name_and_lower_case_email(
    controller, seeded, campania
):
    counts = Region.query.count(), Credentials.query.count()

    result = controller.update_region(campania, f"  {NEW_NAME} ", "  Giunta.Campania@Example.COM ")

    assert result == {
        "id": campania,
        "name": NEW_NAME,
        "email": NEW_EMAIL,
        "message": UPDATED_MESSAGE,
    }
    assert saved_region(seeded.session, campania) == (NEW_NAME, NEW_EMAIL, NEW_EMAIL)
    assert (Region.query.count(), Credentials.query.count()) == counts


def test_rf_ga_2_update_region_keeps_the_password(controller, seeded, campania):
    controller.update_region(campania, NEW_NAME, NEW_EMAIL)

    seeded.session.expire_all()
    credentials = seeded.session.get(Region, campania).credentials
    assert check_password_hash(credentials.password_hash, SEED_PASSWORD)


@pytest.mark.parametrize("email", [CAMPANIA_EMAIL, "REGIONE.Campania@example.com"])
def test_rf_ga_2_own_unchanged_email_is_not_a_conflict(controller, seeded, campania, email):
    result = controller.update_region(campania, NEW_NAME, email)

    assert result["email"] == CAMPANIA_EMAIL
    assert saved_region(seeded.session, campania) == (NEW_NAME, CAMPANIA_EMAIL, CAMPANIA_EMAIL)


@pytest.mark.parametrize(
    "email",
    [
        "regione.lazio@example.com",
        "Regione.Lazio@Example.com",
        "admin@example.com",
        "giulia@example.com",
        "comune.cicciano@example.com",
    ],
)
def test_rf_ga_2_email_of_another_account_is_a_conflict(controller, seeded, campania, email):
    controller.create_region("Regione Lazio", "regione.lazio@example.com")

    with pytest.raises(ConflictError) as error:
        controller.update_region(campania, NEW_NAME, email)

    assert error.value.fields == ["email"]
    assert error.value.message == DUPLICATE_EMAIL_MESSAGE
    assert saved_region(seeded.session, campania) == (
        "Regione Campania",
        CAMPANIA_EMAIL,
        CAMPANIA_EMAIL,
    )


@pytest.mark.parametrize(
    ("name", "email", "fields", "message"),
    [
        ("  ", NEW_EMAIL, ["name"], NAME_MISSING_MESSAGE),
        (None, NEW_EMAIL, ["name"], NAME_MISSING_MESSAGE),
        ("R" * 256, NEW_EMAIL, ["name"], NAME_TOO_LONG_MESSAGE),
        (NEW_NAME, "giunta.campania", ["email"], EMAIL_FORMAT_MESSAGE),
        ("", "", ["name", "email"], INVALID_FIELDS_MESSAGE),
    ],
)
def test_rf_ga_2_missing_or_invalid_field_changes_nothing(
    controller, seeded, campania, name, email, fields, message
):
    with pytest.raises(InvalidDataError) as error:
        controller.update_region(campania, name, email)

    assert error.value.fields == fields
    assert error.value.message == message
    assert saved_region(seeded.session, campania) == (
        "Regione Campania",
        CAMPANIA_EMAIL,
        CAMPANIA_EMAIL,
    )


def test_rf_ga_2_unknown_region_is_not_found(controller):
    with pytest.raises(NotFoundError) as error:
        controller.update_region(UNKNOWN_ID, NEW_NAME, NEW_EMAIL)
    assert error.value.message == REGION_NOT_FOUND_MESSAGE

    with pytest.raises(NotFoundError) as error:
        controller.regenerate_region_credentials(UNKNOWN_ID)
    assert error.value.message == REGION_NOT_FOUND_MESSAGE


def test_rf_ga_2_unknown_region_is_not_found_before_the_fields_are_checked(controller):
    with pytest.raises(NotFoundError):
        controller.update_region(UNKNOWN_ID, "", "")


def test_rf_ga_2_duplicate_saved_by_another_request_meanwhile_is_a_conflict(controller, campania):
    with (
        patch.object(controller.dao, "region_email_exists", side_effect=[False, True]),
        patch.object(controller.dao, "save_region", side_effect=DataPersistenceError()),
        pytest.raises(ConflictError) as error,
    ):
        controller.update_region(campania, NEW_NAME, NEW_EMAIL)

    assert error.value.fields == ["email"]


@pytest.mark.parametrize("email", [NEW_EMAIL, CAMPANIA_EMAIL])
def test_rf_ga_2_refused_write_that_is_not_a_duplicate_stays_a_persistence_error(
    controller, seeded, campania, email
):
    with (
        patch.object(controller.dao, "save_region", side_effect=refused_write(seeded.session)),
        pytest.raises(DataPersistenceError),
    ):
        controller.update_region(campania, NEW_NAME, email)

    assert saved_region(seeded.session, campania) == (
        "Regione Campania",
        CAMPANIA_EMAIL,
        CAMPANIA_EMAIL,
    )


def test_rf_ga_2_unreachable_database_is_reported(controller, campania):
    with (
        patch.object(controller.dao, "get_region", side_effect=DatabaseConnectionError()),
        pytest.raises(DatabaseConnectionError),
    ):
        controller.update_region(campania, NEW_NAME, NEW_EMAIL)
    with (
        patch.object(controller.dao, "save_region", side_effect=DatabaseConnectionError()),
        pytest.raises(DatabaseConnectionError),
    ):
        controller.update_region(campania, NEW_NAME, NEW_EMAIL)


def test_rf_ga_2_regenerated_password_replaces_the_old_one(controller, seeded, campania):
    result = controller.regenerate_region_credentials(campania)

    assert result == {
        "region_id": campania,
        "username": CAMPANIA_EMAIL,
        "password": result["password"],
        "message": NEW_CREDENTIALS_MESSAGE,
    }
    assert len(result["password"]) == 12
    seeded.session.expire_all()
    credentials = seeded.session.get(Region, campania).credentials
    assert credentials.password_hash != result["password"]
    assert check_password_hash(credentials.password_hash, result["password"])
    assert not check_password_hash(credentials.password_hash, SEED_PASSWORD)


def test_rf_ga_2_each_regeneration_gives_a_new_password(controller, campania):
    first = controller.regenerate_region_credentials(campania)["password"]
    second = controller.regenerate_region_credentials(campania)["password"]

    assert first != second


def test_rf_ga_2_regenerated_password_is_never_logged(controller, campania, caplog):
    with caplog.at_level(logging.DEBUG):
        result = controller.regenerate_region_credentials(campania)

    assert result["password"] not in caplog.text
