"""Issues #14 and #35: `RegionDAO` on the seed data (SQLite)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.region_dao import RegionDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials, Installer, Municipality, Region, Role
from seed import seed_database


def test_get_authenticated_municipality_returns_the_municipality(database):
    seed_database()
    cicciano = Municipality.query.filter_by(name="Cicciano").one()

    assert RegionDAO().get_authenticated_municipality(cicciano.id) is cicciano


def test_get_authenticated_municipality_of_an_unknown_id_is_none(database):
    seed_database()

    assert RegionDAO().get_authenticated_municipality(9999) is None


def test_rf_gci_1_list_municipalities_by_name(database):
    seed_database()
    names = [municipality.name for municipality in RegionDAO().list_municipalities()]

    assert names == sorted(names, key=str.lower)
    assert {"Cicciano", "Ottaviano"} <= set(names)


def test_rf_gci_1_list_municipalities_with_the_database_down(database):
    dao = RegionDAO()
    with (
        patch.object(dao.session, "scalars", side_effect=OperationalError("SELECT", {}, None)),
        pytest.raises(DatabaseConnectionError),
    ):
        dao.list_municipalities()


# Issue #35: installers of UC_GR_4.


def new_installer(region, vat_number="05218790652", username="solesud@pec.it"):
    return Installer(
        company_name="SoleSud S.r.l.",
        vat_number=vat_number,
        certified_email=username,
        contact_person="Vincenzo Esposito",
        operating_area="Salerno",
        region_id=region.id,
        credentials=Credentials(username=username, password_hash="hash", role=Role.INSTALLER),
    )


def test_rf_gr_4_vat_number_exists_only_for_registered_ones(database):
    seed_database()

    assert RegionDAO().vat_number_exists("07345120631") is True
    assert RegionDAO().vat_number_exists("05218790652") is False


def test_rf_gr_4_save_installer_saves_it_with_its_credentials(database):
    seed_database()
    campania = Region.query.one()

    saved = RegionDAO().save_installer(new_installer(campania))

    database.session.expire_all()
    installer = database.session.get(Installer, saved.id)
    assert installer.vat_number == "05218790652"
    assert installer.credentials.username == "solesud@pec.it"
    assert installer.credentials.role is Role.INSTALLER


def test_rf_gr_4_duplicate_vat_number_saves_nothing(database):
    seed_database()
    campania = Region.query.one()
    credentials = Credentials.query.count()

    with pytest.raises(DataPersistenceError):
        RegionDAO().save_installer(new_installer(campania, vat_number="07345120631"))

    assert Credentials.query.count() == credentials


def test_rf_gr_4_connection_lost_while_saving_is_a_database_connection_error(database):
    seed_database()
    campania = Region.query.one()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(database.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        RegionDAO().save_installer(new_installer(campania))


def test_rf_gr_4_unreachable_database_is_a_database_connection_error(database):
    seed_database()
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with (
        patch.object(database.session, "scalar", side_effect=unreachable),
        patch.object(database.session, "scalars", side_effect=unreachable),
        patch.object(database.session, "rollback", side_effect=unreachable),
    ):
        with pytest.raises(DatabaseConnectionError):
            RegionDAO().vat_number_exists("05218790652")
        with pytest.raises(DatabaseConnectionError):
            RegionDAO().list_installers(1)


def test_rf_gr_4_list_installers_by_company_name_of_one_region(database):
    seed_database()
    campania = Region.query.one()
    other = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(username="lazio@example.com", password_hash="h", role=Role.REGION),
    )
    database.session.add(other)
    database.session.commit()
    database.session.add(new_installer(other, vat_number="11111111111", username="x@pec.it"))
    database.session.commit()

    installers = RegionDAO().list_installers(campania.id)

    assert [installer.company_name for installer in installers] == [
        "Fotovoltaica Vesuviana S.r.l.",
        "SoleSud S.r.l.",
    ]


def test_rf_gr_4_connection_lost_also_for_the_rollback_is_a_database_connection_error(database):
    seed_database()
    campania = Region.query.one()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(database.session, "commit", side_effect=lost),
        patch.object(database.session, "rollback", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        RegionDAO().save_installer(new_installer(campania))
