"""Issue #46: `InstallerController.lot_has_offers` (RF_GCO_6) and its optional DAO."""

from unittest.mock import create_autospec

import pytest

from dao.installer_dao import InstallerDAO
from dao.installer_dao_interface import InstallerDAOInterface
from services.citizen.citizen_controller import CitizenController
from services.installer.installer_controller import InstallerController
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController


def _controller(dao=None):
    return InstallerController(
        create_autospec(RegionController, instance=True),
        create_autospec(MunicipalityController, instance=True),
        create_autospec(CitizenController, instance=True),
        dao,
    )


@pytest.fixture
def dao():
    return create_autospec(InstallerDAOInterface, instance=True)


def test_rf_gco_6_lot_has_offers_when_the_dao_counts_one(dao):
    dao.count_offers.return_value = 1

    assert _controller(dao).lot_has_offers(7) is True
    dao.count_offers.assert_called_once_with(7)


def test_rf_gco_6_lot_has_no_offers_when_the_dao_counts_none(dao):
    dao.count_offers.return_value = 0

    assert _controller(dao).lot_has_offers(7) is False


def test_rf_gco_6_installer_controller_builds_its_dao_when_none():
    assert isinstance(_controller().dao, InstallerDAO)


def test_rf_gco_6_installer_controller_keeps_the_given_dao(dao):
    assert _controller(dao).dao is dao
