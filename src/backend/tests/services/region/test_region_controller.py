"""Issue #14: `RegionController` delegates to the Region Management DAO."""

from types import SimpleNamespace
from unittest.mock import create_autospec

from dao.region_dao_interface import RegionDAOInterface
from services.region.region_controller import RegionController


def test_get_authenticated_municipality_returns_the_dao_result():
    dao = create_autospec(RegionDAOInterface, instance=True)
    municipality = SimpleNamespace(id=7, name="Cicciano")
    dao.get_authenticated_municipality.return_value = municipality

    assert RegionController(dao).get_authenticated_municipality(7) is municipality
    dao.get_authenticated_municipality.assert_called_once_with(7)
