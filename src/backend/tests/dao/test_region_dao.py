"""Issue #14: `RegionDAO.get_authenticated_municipality` on the seed data (SQLite)."""

from dao.region_dao import RegionDAO
from models import Municipality
from seed import seed_database


def test_get_authenticated_municipality_returns_the_municipality(database):
    seed_database()
    cicciano = Municipality.query.filter_by(name="Cicciano").one()

    assert RegionDAO().get_authenticated_municipality(cicciano.id) is cicciano


def test_get_authenticated_municipality_of_an_unknown_id_is_none(database):
    seed_database()

    assert RegionDAO().get_authenticated_municipality(9999) is None
