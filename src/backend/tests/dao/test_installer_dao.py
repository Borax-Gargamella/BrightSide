"""`InstallerDAO` and `MunicipalityDAO.get_lot` on the seed data (SQLite).

Issue #46: `count_offers` (RF_GCO_6). Issue #47: `get_offer`, `save_offer` and `get_lot` (UC_GI_2).
"Lotto 1" of "Ottaviano Solare 2027" has one offer, of SoleSud; "Lotto 2" none.
"""

from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from dao.installer_dao import InstallerDAO
from dao.municipality_dao import MunicipalityDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Installer, Lot, Offer, OfferStatus
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _id(model, **filters):
    return model.query.filter_by(**filters).one().id


def _offers(database):
    return database.session.scalar(select(func.count()).select_from(Offer))


def test_get_lot_loads_campaign_municipality_and_packages(seeded):
    lot = MunicipalityDAO().get_lot(_id(Lot, name="Lotto 2"))

    seeded.session.expunge_all()
    assert lot.name == "Lotto 2"
    assert lot.campaign.name == "Ottaviano Solare 2027"
    assert lot.campaign.municipality.province == "NA"
    assert sorted(package.name for package in lot.packages) == [
        "Impianto + batteria",
        "Solo impianto",
    ]


def test_get_lot_of_an_unknown_id_is_none(seeded):
    assert MunicipalityDAO().get_lot(99999) is None


def test_get_offer_returns_only_the_offer_of_that_installer(seeded):
    lot_1 = _id(Lot, name="Lotto 1")
    solesud = _id(Installer, company_name="SoleSud S.r.l.")
    vesuviana = _id(Installer, company_name="Fotovoltaica Vesuviana S.r.l.")

    offer = InstallerDAO().get_offer(solesud, lot_1)

    assert (offer.installer_id, offer.lot_id, offer.price_per_kwp) == (solesud, lot_1, 1450.0)
    assert InstallerDAO().get_offer(vesuviana, lot_1) is None


def test_get_offer_with_the_database_down(seeded, mocker):
    mocker.patch.object(
        seeded.session, "scalar", side_effect=OperationalError("SELECT", {}, Exception("down"))
    )

    with pytest.raises(DatabaseConnectionError):
        InstallerDAO().get_offer(1, 1)


def test_save_offer_adds_and_changes_the_row(seeded):
    lot_2 = _id(Lot, name="Lotto 2")
    vesuviana = _id(Installer, company_name="Fotovoltaica Vesuviana S.r.l.")
    offers = _offers(seeded)
    offer = Offer(
        lot_id=lot_2,
        installer_id=vesuviana,
        price_per_kwp=1400.0,
        warranty_years=10,
        installation_days=30,
        status=OfferStatus.SUBMITTED,
    )

    saved = InstallerDAO().save_offer(offer)
    saved.status = OfferStatus.WITHDRAWN
    InstallerDAO().save_offer(saved)

    seeded.session.expire_all()
    assert _offers(seeded) == offers + 1
    assert seeded.session.get(Offer, saved.id).status is OfferStatus.WITHDRAWN


def test_save_offer_twice_for_the_same_lot_and_installer_is_refused(seeded):
    lot_1 = _id(Lot, name="Lotto 1")
    solesud = _id(Installer, company_name="SoleSud S.r.l.")
    offers = _offers(seeded)
    duplicate = Offer(
        lot_id=lot_1,
        installer_id=solesud,
        price_per_kwp=1300.0,
        warranty_years=10,
        installation_days=30,
        status=OfferStatus.SUBMITTED,
    )

    with pytest.raises(DataPersistenceError):
        InstallerDAO().save_offer(duplicate)

    assert _offers(seeded) == offers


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
