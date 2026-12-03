"""Issue #36: `AdminController` creates and lists the regions (RF_GA_1), on the seed data."""

import logging
from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash

from dao.admin_dao import AdminDAO
from dao.user_dao import UserDAO
from errors import ConflictError, DatabaseConnectionError, DataPersistenceError, InvalidDataError
from models import Credentials, Region, Role
from seed import seed_database
from services.admin.admin_controller import (
    DUPLICATE_EMAIL_MESSAGE,
    EMAIL_FORMAT_MESSAGE,
    EMAIL_MISSING_MESSAGE,
    EMAIL_TOO_LONG_MESSAGE,
    INVALID_FIELDS_MESSAGE,
    NAME_MISSING_MESSAGE,
    NAME_TOO_LONG_MESSAGE,
    REGISTERED_MESSAGE,
    AdminController,
)
from services.user.user_controller import UserController

LAZIO = "Regione Lazio"
LAZIO_EMAIL = "regione.lazio@example.com"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def controller(seeded):
    return AdminController(AdminDAO(), UserController(UserDAO()))


def counts():
    return Region.query.count(), Credentials.query.count()


def test_rf_ga_1_region_created_with_hashed_password(controller, seeded):
    regions, credentials = counts()

    result = controller.create_region(LAZIO, LAZIO_EMAIL)

    assert set(result) == {"region_id", "username", "password", "message"}
    assert result["username"] == LAZIO_EMAIL
    assert result["message"] == REGISTERED_MESSAGE
    assert len(result["password"]) == 12
    assert counts() == (regions + 1, credentials + 1)
    seeded.session.expire_all()
    region = seeded.session.get(Region, result["region_id"])
    assert (region.name, region.email) == (LAZIO, LAZIO_EMAIL)
    assert region.credentials.username == LAZIO_EMAIL
    assert region.credentials.role is Role.REGION
    assert region.credentials.active is True
    assert region.credentials.password_hash != result["password"]
    assert check_password_hash(region.credentials.password_hash, result["password"])


def test_rf_ga_1_texts_are_trimmed_and_the_email_lower_cased(controller, seeded):
    result = controller.create_region("  Regione Lazio  ", "  Regione.Lazio@Example.COM ")

    region = seeded.session.get(Region, result["region_id"])
    assert region.name == LAZIO
    assert region.email == LAZIO_EMAIL
    assert result["username"] == LAZIO_EMAIL


def test_rf_ga_1_password_is_never_logged(controller, caplog):
    with caplog.at_level(logging.DEBUG):
        result = controller.create_region(LAZIO, LAZIO_EMAIL)

    assert result["password"] not in caplog.text


@pytest.mark.parametrize(
    ("name", "email", "fields", "message"),
    [
        ("", LAZIO_EMAIL, ["name"], NAME_MISSING_MESSAGE),
        ("   ", LAZIO_EMAIL, ["name"], NAME_MISSING_MESSAGE),
        (None, LAZIO_EMAIL, ["name"], NAME_MISSING_MESSAGE),
        (12, LAZIO_EMAIL, ["name"], NAME_MISSING_MESSAGE),
        ("R" * 256, LAZIO_EMAIL, ["name"], NAME_TOO_LONG_MESSAGE),
        (LAZIO, "", ["email"], EMAIL_MISSING_MESSAGE),
        (LAZIO, None, ["email"], EMAIL_MISSING_MESSAGE),
        (LAZIO, "regione.lazio.example.com", ["email"], EMAIL_FORMAT_MESSAGE),
        (LAZIO, "regione@lazio", ["email"], EMAIL_FORMAT_MESSAGE),
        (LAZIO, "a@" + "b" * 251 + ".it", ["email"], EMAIL_TOO_LONG_MESSAGE),
        ("", "", ["name", "email"], INVALID_FIELDS_MESSAGE),
        (None, "lazio", ["name", "email"], INVALID_FIELDS_MESSAGE),
    ],
)
def test_rf_ga_1_missing_or_invalid_field_saves_nothing(controller, name, email, fields, message):
    before = counts()

    with pytest.raises(InvalidDataError) as error:
        controller.create_region(name, email)

    assert error.value.fields == fields
    assert error.value.message == message
    assert counts() == before


def test_rf_ga_1_longest_name_and_email_are_accepted(controller, seeded):
    email = "a@" + "b" * 250 + ".it"

    result = controller.create_region("R" * 255, email)

    region = seeded.session.get(Region, result["region_id"])
    assert len(region.name) == 255
    assert len(region.email) == 255


@pytest.mark.parametrize(
    "email",
    [
        "regione.campania@example.com",
        "REGIONE.CAMPANIA@example.com",
        "admin@example.com",
        "giulia@example.com",
    ],
)
def test_rf_ga_1_duplicate_email_is_a_conflict(controller, email):
    before = counts()

    with pytest.raises(ConflictError) as error:
        controller.create_region(LAZIO, email)

    assert error.value.fields == ["email"]
    assert error.value.message == DUPLICATE_EMAIL_MESSAGE
    assert counts() == before


def test_rf_ga_1_duplicate_saved_by_another_request_meanwhile_is_a_conflict(controller):
    # The checks pass, then another request saves the same e-mail before this one.
    with (
        patch.object(controller.dao, "region_email_exists", side_effect=[False, True]),
        patch.object(controller.dao, "save_region", side_effect=DataPersistenceError()),
        pytest.raises(ConflictError) as error,
    ):
        controller.create_region(LAZIO, LAZIO_EMAIL)

    assert error.value.fields == ["email"]


def test_rf_ga_1_refused_write_that_is_not_a_duplicate_stays_a_persistence_error(controller):
    before = counts()

    with (
        patch.object(controller.dao, "save_region", side_effect=DataPersistenceError()),
        pytest.raises(DataPersistenceError),
    ):
        controller.create_region(LAZIO, LAZIO_EMAIL)

    assert counts() == before


def test_rf_ga_1_unreachable_database_is_reported(controller):
    with (
        patch.object(controller.dao, "save_region", side_effect=DatabaseConnectionError()),
        pytest.raises(DatabaseConnectionError),
    ):
        controller.create_region(LAZIO, LAZIO_EMAIL)


def test_rf_ga_1_list_regions_by_name_without_credentials(controller):
    controller.create_region(LAZIO, LAZIO_EMAIL)
    controller.create_region("Regione Basilicata", "basilicata@example.com")

    regions = controller.list_regions()

    assert [region["name"] for region in regions] == [
        "Regione Basilicata",
        "Regione Campania",
        LAZIO,
    ]
    assert all(set(region) == {"id", "name", "email"} for region in regions)
    assert regions[1]["email"] == "regione.campania@example.com"


def test_rf_ga_1_default_controller_uses_the_database_of_the_request(seeded):
    controller = AdminController.default()

    assert isinstance(controller.dao, AdminDAO)
    assert isinstance(controller.user_controller, UserController)
    assert [region["name"] for region in controller.list_regions()] == ["Regione Campania"]


def test_rf_ga_1_without_user_controller_one_is_created(seeded):
    controller = AdminController(AdminDAO())

    assert isinstance(controller.user_controller, UserController)
