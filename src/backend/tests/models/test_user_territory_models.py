from sqlalchemy import inspect
from werkzeug.security import check_password_hash, generate_password_hash

from models import Citizen, Credentials, Installer, IseeBand, Municipality, Region, Role


def _credentials(username, role):
    return Credentials(
        username=username, password_hash=generate_password_hash("Password1"), role=role
    )


def test_one_row_per_user_and_territory_model_is_saved_and_read_back(database):
    region = Region(
        name="Regione Campania",
        email="regione@example.com",
        credentials=_credentials("regione@example.com", Role.REGION),
    )
    municipality = Municipality(
        name="Cicciano",
        province="NA",
        email="comune@example.com",
        region=region,
        credentials=_credentials("comune@example.com", Role.MUNICIPALITY),
    )
    installer = Installer(
        company_name="SoleSud S.r.l.",
        vat_number="01234567890",
        certified_email="solesud@pec.example.com",
        contact_person="Vincenzo",
        operating_area="Salerno",
        region=region,
        credentials=_credentials("solesud@example.com", Role.INSTALLER),
    )
    citizen = Citizen(
        first_name="Giulia",
        last_name="Esposito",
        email="giulia@example.com",
        isee_band=IseeBand.LOW,
        municipality=municipality,
        credentials=_credentials("giulia@example.com", Role.CITIZEN),
    )
    database.session.add_all([region, municipality, installer, citizen])
    database.session.commit()
    database.session.expire_all()

    assert database.session.query(Credentials).count() == 4
    saved_region = database.session.query(Region).one()
    assert saved_region.name == "Regione Campania"
    assert saved_region.credentials.role is Role.REGION
    assert [m.name for m in saved_region.municipalities] == ["Cicciano"]
    assert [i.vat_number for i in saved_region.installers] == ["01234567890"]
    saved_citizen = database.session.query(Citizen).one()
    assert saved_citizen.municipality.name == "Cicciano"
    assert saved_citizen.isee_band is IseeBand.LOW
    assert saved_citizen.credentials.active is True
    assert database.session.query(Municipality).one().citizens == [saved_citizen]
    assert database.session.query(Installer).one().credentials.role is Role.INSTALLER


def test_citizen_isee_band_is_optional(database):
    region = Region(
        name="Regione Campania",
        email="regione@example.com",
        credentials=_credentials("regione@example.com", Role.REGION),
    )
    municipality = Municipality(
        name="Cicciano",
        province="NA",
        email="comune@example.com",
        region=region,
        credentials=_credentials("comune@example.com", Role.MUNICIPALITY),
    )
    citizen = Citizen(
        first_name="Giulia",
        last_name="Esposito",
        email="giulia@example.com",
        municipality=municipality,
        credentials=_credentials("giulia@example.com", Role.CITIZEN),
    )
    database.session.add(citizen)
    database.session.commit()

    assert database.session.query(Citizen).one().isee_band is None


def test_no_column_stores_a_password_in_clear_text(database):
    credentials = _credentials("utente@example.com", Role.ADMIN)
    database.session.add(credentials)
    database.session.commit()

    columns = [column["name"] for column in inspect(database.engine).get_columns("credentials")]
    assert "password" not in columns
    stored = database.session.query(Credentials).one().password_hash
    assert stored != "Password1"
    assert check_password_hash(stored, "Password1")
