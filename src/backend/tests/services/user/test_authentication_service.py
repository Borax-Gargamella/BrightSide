"""Part 1 of issue #12: login, logout and token check with a mocked DAO."""

import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from dao.user_dao_interface import UserDAOInterface
from errors import BrightSideError, ForbiddenError, UnauthorizedError
from models.credentials import Role
from services.user.authentication_service import (
    DISABLED_ACCOUNT_MESSAGE,
    EXPIRED_SESSION_MESSAGE,
    INVALID_CREDENTIALS_MESSAGE,
    TOKEN_LIFETIME,
    AuthenticationService,
)

PASSWORD = "BrightSide2026"
PASSWORD_HASH = generate_password_hash(PASSWORD)


class FakeClock:
    """Time that the tests move forward by hand."""

    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta.total_seconds()


def credentials(role=Role.CITIZEN, active=True, credentials_id=7):
    return SimpleNamespace(
        id=credentials_id,
        username="giulia@example.com",
        password_hash=PASSWORD_HASH,
        role=role,
        active=active,
    )


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def dao(mocker):
    dao = mocker.Mock(spec=UserDAOInterface)
    dao.find_credentials.return_value = credentials()
    dao.find_profile_id.return_value = 3
    return dao


@pytest.fixture
def service(dao, clock):
    return AuthenticationService(dao, "test-secret", clock=clock)


@pytest.mark.parametrize("role", [Role.CITIZEN, Role.MUNICIPALITY, Role.INSTALLER, Role.REGION])
def test_rf_gu_1_login_without_a_profile_is_a_system_error(service, dao, role):
    dao.find_credentials.return_value = credentials(role=role)
    dao.find_profile_id.return_value = None

    with pytest.raises(BrightSideError) as error:
        service.login("giulia@example.com", PASSWORD)

    assert type(error.value) is BrightSideError
    assert error.value.status == 500


def test_rf_gu_1_valid_login_returns_token_role_and_profile_id(service, dao):
    result = service.login("giulia@example.com", PASSWORD)

    assert set(result) == {"token", "role", "user_id"}
    assert result["role"] == "CITIZEN"
    assert result["user_id"] == 3
    dao.find_credentials.assert_called_once_with("giulia@example.com")
    dao.find_profile_id.assert_called_once_with(7, Role.CITIZEN)
    assert service.verify_token(result["token"]) == {
        "credentials_id": 7,
        "role": Role.CITIZEN,
        "user_id": 3,
    }


def test_rf_gu_1_admin_login_has_no_profile_id(service, dao):
    dao.find_credentials.return_value = credentials(role=Role.ADMIN)
    dao.find_profile_id.return_value = None

    result = service.login("admin@example.com", PASSWORD)

    assert result["role"] == "ADMIN"
    assert result["user_id"] is None
    assert service.verify_token(result["token"])["user_id"] is None


def test_rf_gu_1_wrong_password_is_rejected(service):
    with pytest.raises(UnauthorizedError) as error:
        service.login("giulia@example.com", "wrong-password")

    assert error.value.message == INVALID_CREDENTIALS_MESSAGE
    assert error.value.status == 401


def test_rf_gu_1_unknown_user_gets_the_same_message_as_a_wrong_password(service, dao):
    dao.find_credentials.return_value = None

    with pytest.raises(UnauthorizedError) as error:
        service.login("nobody@example.com", PASSWORD)

    assert error.value.message == INVALID_CREDENTIALS_MESSAGE
    dao.find_profile_id.assert_not_called()


def test_rf_gu_1_disabled_account_is_forbidden(service, dao):
    dao.find_credentials.return_value = credentials(active=False)

    with pytest.raises(ForbiddenError) as error:
        service.login("giulia@example.com", PASSWORD)

    assert error.value.message == DISABLED_ACCOUNT_MESSAGE
    assert error.value.status == 403


def test_rf_gu_1_disabled_account_with_wrong_password_does_not_reveal_it(service, dao):
    dao.find_credentials.return_value = credentials(active=False)

    with pytest.raises(UnauthorizedError):
        service.login("giulia@example.com", "wrong-password")


def test_rf_gu_1_token_expires_after_its_lifetime(service, clock):
    token = service.login("giulia@example.com", PASSWORD)["token"]

    clock.advance(TOKEN_LIFETIME - timedelta(seconds=1))
    assert service.verify_token(token)["user_id"] == 3

    clock.advance(timedelta(seconds=1))
    with pytest.raises(UnauthorizedError) as error:
        service.verify_token(token)
    assert error.value.message == EXPIRED_SESSION_MESSAGE


def test_rf_gu_1_token_lifetime_is_thirty_days():
    assert timedelta(days=30) == TOKEN_LIFETIME


def test_rf_gu_4_token_after_logout_is_rejected(service):
    token = service.login("giulia@example.com", PASSWORD)["token"]

    service.logout(token)

    with pytest.raises(UnauthorizedError):
        service.verify_token(token)
    with pytest.raises(UnauthorizedError):
        service.logout(token)


def test_rf_gu_4_logout_leaves_other_tokens_valid(service):
    first = service.login("giulia@example.com", PASSWORD)["token"]
    second = service.login("giulia@example.com", PASSWORD)["token"]

    service.logout(first)

    assert first != second
    assert service.verify_token(second)["role"] == Role.CITIZEN


def test_rf_gu_4_logged_out_tokens_leave_the_deny_list_when_they_expire(service, clock):
    old = service.login("giulia@example.com", PASSWORD)["token"]
    service.logout(old)
    clock.advance(TOKEN_LIFETIME)

    new = service.login("giulia@example.com", PASSWORD)["token"]
    service.logout(new)

    assert old not in service._denied
    assert new in service._denied


@pytest.mark.parametrize(
    "token",
    ["", "not-a-token", "eyJmb28iOiJiYXIifQ.forged"],
)
def test_rf_gu_1_malformed_or_forged_token_is_rejected(service, token):
    with pytest.raises(UnauthorizedError):
        service.verify_token(token)


def test_rf_gu_1_token_signed_with_another_key_is_rejected(dao, clock, service):
    other = AuthenticationService(dao, "another-secret", clock=clock)
    token = other.login("giulia@example.com", PASSWORD)["token"]

    with pytest.raises(UnauthorizedError):
        service.verify_token(token)


def test_rf_gu_1_signed_payload_without_required_keys_is_rejected(service):
    token = service._serializer.dumps({"role": "CITIZEN", "exp": 9e12})

    with pytest.raises(UnauthorizedError):
        service.verify_token(token)


def test_rf_gu_1_missing_secret_key_is_refused(dao):
    with pytest.raises(ValueError):
        AuthenticationService(dao, "")


def test_rf_gu_1_password_hash_never_appears_in_results_or_logs(service, caplog):
    caplog.set_level(logging.DEBUG)

    result = service.login("giulia@example.com", PASSWORD)
    verified = service.verify_token(result["token"])
    with pytest.raises(UnauthorizedError):
        service.login("giulia@example.com", "wrong-password")

    for text in (str(result), str(verified), caplog.text):
        assert PASSWORD_HASH not in text
        assert PASSWORD not in text
    assert PASSWORD_HASH not in service._serializer.loads(result["token"]).values()


SUMMARY = {
    "first_name": "Giulia",
    "last_name": "Esposito",
    "email": "giulia@example.com",
    "municipality": "Cicciano",
    "province": "NA",
}


def test_rf_gu_1_describe_user_adds_the_citizen_summary(service, dao):
    dao.find_citizen_summary.return_value = SUMMARY

    described = service.describe_user({"credentials_id": 7, "role": Role.CITIZEN, "user_id": 3})

    assert described == {"role": "CITIZEN", "user_id": 3, **SUMMARY}
    dao.find_citizen_summary.assert_called_once_with(3)


@pytest.mark.parametrize("role", [Role.MUNICIPALITY, Role.INSTALLER, Role.REGION, Role.ADMIN])
def test_rf_gu_1_describe_user_of_other_roles_reads_nothing(service, dao, role):
    user_id = None if role == Role.ADMIN else 1

    described = service.describe_user({"credentials_id": 7, "role": role, "user_id": user_id})

    assert described == {"role": role.value, "user_id": user_id}
    dao.find_citizen_summary.assert_not_called()


def test_rf_gu_1_describe_user_of_a_citizen_without_profile(service, dao):
    dao.find_citizen_summary.return_value = None

    described = service.describe_user({"credentials_id": 7, "role": Role.CITIZEN, "user_id": 3})

    assert described == {"role": "CITIZEN", "user_id": 3}
