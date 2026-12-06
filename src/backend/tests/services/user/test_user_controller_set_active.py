"""Issue #74: `UserController.set_active` (RF_GR_3)."""

from unittest.mock import create_autospec

import pytest

from dao.user_dao_interface import UserDAOInterface
from errors import NotFoundError
from services.user.user_controller import UserController


@pytest.fixture
def dao():
    dao = create_autospec(UserDAOInterface, instance=True)
    dao.update_active.return_value = True
    return dao


@pytest.mark.parametrize("active", [False, True])
def test_rf_gr_3_set_active_saves_the_flag(dao, active):
    assert UserController(dao).set_active(7, active) is None

    dao.update_active.assert_called_once_with(7, active)
    dao.save_credentials.assert_not_called()
    dao.update_password_hash.assert_not_called()


def test_rf_gr_3_set_active_of_unknown_credentials_is_not_found(dao):
    dao.update_active.return_value = False

    with pytest.raises(NotFoundError):
        UserController(dao).set_active(999999, False)
