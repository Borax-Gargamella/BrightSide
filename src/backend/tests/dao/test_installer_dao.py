"""Issue #46: `InstallerDAO.count_offers` (RF_GCO_6) on the seed data (SQLite).

"Lotto 1" of "Ottaviano Solare 2027" has one offer, of SoleSud; "Lotto 2" none.
"""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.installer_dao import InstallerDAO
from errors import DatabaseConnectionError
from models import Installer, Lot, Offer, OfferStatus
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _lot(database, name):
    return database.session.query(Lot).filter_by(name=name).one()


def test_rf_gco_6_count_offers_of_a_lot_with_an_offer(seeded):
    assert InstallerDAO().count_offers(_lot(seeded, "Lotto 1").id) == 1


def test_rf_gco_6_count_offers_of_a_lot_without_offers(seeded):
    assert InstallerDAO().count_offers(_lot(seeded, "Lotto 2").id) == 0


def test_rf_gco_6_count_offers_of_an_unknown_lot_is_zero(seeded):
    assert InstallerDAO().count_offers(999999) == 0


def test_rf_gco_6_count_offers_counts_withdrawn_offers(seeded):
    lot = _lot(seeded, "Lotto 2")
    installer = seeded.session.query(Installer).filter_by(vat_number="07345120631").one()
    seeded.session.add(
        Offer(
            price_per_kwp=1500.0,
            warranty_years=10,
            installation_days=30,
            status=OfferStatus.WITHDRAWN,
            lot=lot,
            installer=installer,
        )
    )
    seeded.session.commit()

    assert InstallerDAO().count_offers(lot.id) == 1


def test_rf_gco_6_count_offers_database_error(seeded):
    dao = InstallerDAO()
    error = OperationalError("SELECT", {}, Exception("connection lost"))

    with (
        patch.object(dao.session, "scalar", side_effect=error),
        pytest.raises(DatabaseConnectionError),
    ):
        dao.count_offers(1)
