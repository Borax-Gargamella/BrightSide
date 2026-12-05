"""Issue #37: `RegionDAO` saves, finds and lists the municipalities of a region (RF_GR_5)."""

from unittest.mock import patch

import pytest
from sqlalchemy.exc import OperationalError

from dao.region_dao import RegionDAO
from errors import DatabaseConnectionError, DataPersistenceError
from models import Credentials, Municipality, Region, Role
from seed import seed_database


def new_municipality(region, name="Pomigliano d'Arco", username="comune.pomigliano@pec.it"):
    return Municipality(
        name=name,
        province="NA",
        email=username,
        region_id=region.id,
        credentials=Credentials(username=username, password_hash="hash", role=Role.MUNICIPALITY),
    )


def test_rf_gr_5_save_municipality_saves_it_with_its_credentials(database):
    seed_database()
    campania = Region.query.one()

    saved = RegionDAO().save_municipality(new_municipality(campania))

    database.session.expire_all()
    municipality = database.session.get(Municipality, saved.id)
    assert (municipality.name, municipality.province) == ("Pomigliano d'Arco", "NA")
    assert municipality.email == "comune.pomigliano@pec.it"
    assert municipality.region_id == campania.id
    assert municipality.credentials.username == "comune.pomigliano@pec.it"
    assert municipality.credentials.role is Role.MUNICIPALITY


def test_rf_gr_5_duplicate_username_saves_nothing(database):
    seed_database()
    campania = Region.query.one()
    municipalities = Municipality.query.count()
    credentials = Credentials.query.count()

    with pytest.raises(DataPersistenceError):
        RegionDAO().save_municipality(new_municipality(campania, username="giulia@example.com"))

    assert Municipality.query.count() == municipalities
    assert Credentials.query.count() == credentials


def test_rf_gr_5_municipality_exists_ignores_the_case_of_the_name(database):
    seed_database()

    assert RegionDAO().municipality_exists("Cicciano", "NA") is True
    assert RegionDAO().municipality_exists("cicciano", "NA") is True
    assert RegionDAO().municipality_exists("Cicciano", "SA") is False
    assert RegionDAO().municipality_exists("Pomigliano d'Arco", "NA") is False


def test_rf_gr_5_list_municipalities_of_one_region_by_name(database):
    seed_database()
    campania = Region.query.one()
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(username="lazio@example.com", password_hash="h", role=Role.REGION),
    )
    database.session.add(lazio)
    database.session.commit()
    RegionDAO().save_municipality(
        new_municipality(lazio, name="Anzio", username="comune.anzio@pec.it")
    )

    names = [municipality.name for municipality in RegionDAO().list_municipalities(campania.id)]

    assert names == ["Battipaglia", "Cicciano", "Nola", "Ottaviano"]
    everyone = [municipality.name for municipality in RegionDAO().list_municipalities()]
    assert everyone == ["Anzio", "Battipaglia", "Cicciano", "Nola", "Ottaviano"]


def test_rf_gr_5_connection_lost_while_saving_is_a_database_connection_error(database):
    seed_database()
    campania = Region.query.one()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(database.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        RegionDAO().save_municipality(new_municipality(campania))


def test_rf_gr_5_connection_lost_also_for_the_rollback_is_a_database_connection_error(database):
    seed_database()
    campania = Region.query.one()
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(database.session, "commit", side_effect=lost),
        patch.object(database.session, "rollback", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        RegionDAO().save_municipality(new_municipality(campania))


def test_rf_gr_5_unreachable_database_is_a_database_connection_error(database):
    seed_database()
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with (
        patch.object(database.session, "scalar", side_effect=unreachable),
        patch.object(database.session, "scalars", side_effect=unreachable),
        patch.object(database.session, "rollback", side_effect=unreachable),
    ):
        with pytest.raises(DatabaseConnectionError):
            RegionDAO().municipality_exists("Cicciano", "NA")
        with pytest.raises(DatabaseConnectionError):
            RegionDAO().list_municipalities(1)
