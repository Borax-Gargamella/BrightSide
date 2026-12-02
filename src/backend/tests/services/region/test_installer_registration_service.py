"""Test frames of UC_GR_4 (docs/spec/test/cp_UC_GR_4.md, test plan C10_TP 9.5).

`InstallerRegistrationService.register_installer` runs on the real DAOs and the seed data
(SQLite). The user is the Regione Campania; the seed data hold «Fotovoltaica Vesuviana S.r.l.»
with VAT number 07345120631, as in the precondition of the test plan. N and M are the numbers
of installers and credentials before the test.
"""

from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from werkzeug.security import check_password_hash

from dao.region_dao import RegionDAO
from dao.user_dao import UserDAO
from errors import (
    ConflictError,
    DatabaseConnectionError,
    DataPersistenceError,
    InvalidDataError,
)
from models import Credentials, Installer, Region, Role
from seed import seed_database
from services.region.installer_data_validator import (
    CERTIFIED_EMAIL_FORMAT_MESSAGE,
    CERTIFIED_EMAIL_MISSING_MESSAGE,
    COMPANY_NAME_MISSING_MESSAGE,
    COMPANY_NAME_TOO_LONG_MESSAGE,
    CONTACT_PERSON_MISSING_MESSAGE,
    DUPLICATE_VAT_NUMBER_MESSAGE,
    OPERATING_AREA_MISSING_MESSAGE,
    VAT_NUMBER_FORMAT_MESSAGE,
    VAT_NUMBER_MISSING_MESSAGE,
)
from services.region.installer_registration_service import (
    DUPLICATE_CERTIFIED_EMAIL_MESSAGE,
    REGISTERED_MESSAGE,
    InstallerRegistrationService,
)
from services.user.user_controller import UserController

DATABASE_MESSAGE = "Impossibile connettersi al database, riprovare più tardi"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


@pytest.fixture
def service(seeded):
    return InstallerRegistrationService(RegionDAO(), UserController(UserDAO()))


@pytest.fixture
def campania(seeded):
    return Region.query.filter_by(name="Regione Campania").one()


def data(**changes):
    """The valid input of the test frames, with the given changes.

    «Provincia di Salerno» of the test plan is stored as «Salerno» (cp_UC_GR_4.md).
    """
    installer_data = {
        "company_name": "SoleSud S.r.l.",
        "vat_number": "05218790652",
        "certified_email": "solesud@pec.it",
        "contact_person": "Vincenzo Esposito",
        "operating_area": "Salerno",
    }
    return installer_data | changes


def rows(database):
    """Number of installers (N) and of credentials (M)."""
    installers = database.session.scalar(select(func.count()).select_from(Installer))
    credentials = database.session.scalar(select(func.count()).select_from(Credentials))
    return installers, credentials


def refused(database, service, region, error_type, installer_data):
    """Call the service, expect [error_type], check that N and M did not change."""
    before = rows(database)

    with pytest.raises(error_type) as caught:
        service.register_installer(installer_data, region.id)

    database.session.rollback()
    assert rows(database) == before
    return caught.value


def test_tc_gr_4_1_company_name_empty(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(company_name=""))

    assert error.status == 400
    assert error.code == "INVALID_DATA"
    assert error.fields == ["company_name"]
    assert error.message == COMPANY_NAME_MISSING_MESSAGE


def test_tc_gr_4_1_company_name_of_only_spaces_is_empty(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(company_name="   "))

    assert error.fields == ["company_name"]
    assert error.message == COMPANY_NAME_MISSING_MESSAGE


def test_tc_gr_4_2_company_name_of_256_characters(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(company_name="S" * 256))

    assert error.status == 400
    assert error.fields == ["company_name"]
    assert error.message == COMPANY_NAME_TOO_LONG_MESSAGE


def test_tc_gr_4_3_vat_number_empty(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(vat_number=""))

    assert error.status == 400
    assert error.fields == ["vat_number"]
    assert error.message == VAT_NUMBER_MISSING_MESSAGE


def test_tc_gr_4_4_vat_number_not_11_digits(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(vat_number="0521879065A"))

    assert error.status == 400
    assert error.fields == ["vat_number"]
    assert error.message == VAT_NUMBER_FORMAT_MESSAGE


def test_tc_gr_4_5_vat_number_already_registered(seeded, service, campania):
    error = refused(
        seeded,
        service,
        campania,
        InvalidDataError,
        data(company_name="Vesuviana Impianti S.r.l.", vat_number="07345120631"),
    )

    assert error.status == 400
    assert error.code == "INVALID_DATA"
    assert error.fields == ["vat_number"]
    assert error.message == DUPLICATE_VAT_NUMBER_MESSAGE
    assert error.message == "Attenzione: Partita IVA già registrata nel sistema"


def test_tc_gr_4_6_certified_email_empty(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(certified_email=""))

    assert error.status == 400
    assert error.fields == ["certified_email"]
    assert error.message == CERTIFIED_EMAIL_MISSING_MESSAGE


def test_tc_gr_4_7_certified_email_without_at(seeded, service, campania):
    error = refused(
        seeded, service, campania, InvalidDataError, data(certified_email="solesud.pec.it")
    )

    assert error.status == 400
    assert error.fields == ["certified_email"]
    assert error.message == CERTIFIED_EMAIL_FORMAT_MESSAGE


def test_tc_gr_4_8_contact_person_empty(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(contact_person=""))

    assert error.status == 400
    assert error.fields == ["contact_person"]
    assert error.message == CONTACT_PERSON_MISSING_MESSAGE


def test_tc_gr_4_9_operating_area_not_selected(seeded, service, campania):
    error = refused(seeded, service, campania, InvalidDataError, data(operating_area=None))

    assert error.status == 400
    assert error.fields == ["operating_area"]
    assert error.message == OPERATING_AREA_MISSING_MESSAGE


def test_tc_gr_4_10_database_unreachable(seeded, service, campania):
    before = rows(seeded)
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with (
        patch.object(seeded.session, "scalar", side_effect=unreachable),
        patch.object(seeded.session, "scalars", side_effect=unreachable),
        pytest.raises(DatabaseConnectionError) as caught,
    ):
        service.register_installer(data(), campania.id)

    error = caught.value
    assert error.status == 503
    assert error.code == "DATABASE_CONNECTION_ERROR"
    assert error.message == DATABASE_MESSAGE
    assert rows(seeded) == before


def test_tc_gr_4_10_connection_lost_while_saving(seeded, service, campania):
    before = rows(seeded)
    lost = OperationalError("COMMIT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "commit", side_effect=lost),
        pytest.raises(DatabaseConnectionError) as caught,
    ):
        service.register_installer(data(), campania.id)

    assert caught.value.message == DATABASE_MESSAGE
    assert rows(seeded) == before


def test_tc_gr_4_10_connection_lost_while_checking_the_pec(seeded, service, campania):
    before = rows(seeded)
    lost = OperationalError("SELECT", {}, Exception("connection lost"))

    # The VAT number check (`scalar`) works, the PEC check (`scalars`) does not.
    with (
        patch.object(seeded.session, "scalars", side_effect=lost),
        pytest.raises(DatabaseConnectionError) as caught,
    ):
        service.register_installer(data(), campania.id)

    assert caught.value.message == DATABASE_MESSAGE
    assert rows(seeded) == before


def test_tc_gr_4_11_installer_registered_with_hashed_password(seeded, service, campania):
    installers, credentials = rows(seeded)

    result = service.register_installer(data(), campania.id)

    seeded.session.expire_all()
    assert rows(seeded) == (installers + 1, credentials + 1)
    assert result["message"] == REGISTERED_MESSAGE == "Azienda registrata con successo"
    assert result["username"] == "solesud@pec.it"
    installer = seeded.session.get(Installer, result["installer_id"])
    assert installer.company_name == "SoleSud S.r.l."
    assert installer.vat_number == "05218790652"
    assert installer.certified_email == "solesud@pec.it"
    assert installer.contact_person == "Vincenzo Esposito"
    assert installer.operating_area == "Salerno"
    assert installer.region_id == campania.id
    saved = installer.credentials
    assert saved.username == "solesud@pec.it"
    assert saved.role is Role.INSTALLER
    assert saved.active is True
    # The row holds only the salted hash of the password shown to the region.
    password = result["password"]
    assert saved.password_hash != password
    assert password not in saved.password_hash
    assert check_password_hash(saved.password_hash, password)


def test_rf_gr_4_texts_are_saved_without_spaces_and_the_pec_in_lower_case(
    seeded, service, campania
):
    result = service.register_installer(
        data(company_name="  SoleSud S.r.l. ", certified_email=" SoleSud@PEC.it "), campania.id
    )

    installer = seeded.session.get(Installer, result["installer_id"])
    assert installer.company_name == "SoleSud S.r.l."
    assert installer.certified_email == "solesud@pec.it"
    assert result["username"] == "solesud@pec.it"


def test_rf_gr_4_every_invalid_field_is_reported_together(seeded, service, campania):
    error = refused(
        seeded,
        service,
        campania,
        InvalidDataError,
        {"company_name": "", "vat_number": "123", "certified_email": "solesud.pec.it"},
    )

    assert error.fields == [
        "company_name",
        "vat_number",
        "certified_email",
        "contact_person",
        "operating_area",
    ]


def test_rf_gr_4_pec_already_used_is_a_conflict(seeded, service, campania):
    error = refused(
        seeded, service, campania, ConflictError, data(certified_email="Solesud@Example.com")
    )

    assert error.status == 409
    assert error.fields == ["certified_email"]
    assert error.message == DUPLICATE_CERTIFIED_EMAIL_MESSAGE


def test_rf_gr_4_vat_number_saved_by_another_request_meanwhile(seeded, service, campania):
    # The VAT number is free when checked, then another request saves it first: the
    # database refuses the duplicate, and the user gets the message of flow 4.a2.
    seeded.session.add(
        Installer(
            company_name="Altra S.r.l.",
            vat_number="05218790652",
            certified_email="altra@pec.it",
            contact_person="Anna",
            operating_area="Napoli",
            region_id=campania.id,
            credentials=Credentials(
                username="altra@pec.it", password_hash="x", role=Role.INSTALLER
            ),
        )
    )
    seeded.session.commit()

    with patch.object(service.dao, "vat_number_exists", side_effect=[False, True]):
        error = refused(seeded, service, campania, InvalidDataError, data())

    assert error.fields == ["vat_number"]
    assert error.message == DUPLICATE_VAT_NUMBER_MESSAGE


def test_rf_gr_4_pec_saved_by_another_request_meanwhile(seeded, service, campania):
    # The PEC is free when checked, then another account takes it first.
    seeded.session.add(Credentials(username="solesud@pec.it", password_hash="x", role=Role.CITIZEN))
    seeded.session.commit()

    with patch.object(service.user_controller, "username_exists", side_effect=[False, True]):
        error = refused(seeded, service, campania, ConflictError, data())

    assert error.fields == ["certified_email"]
    assert error.message == DUPLICATE_CERTIFIED_EMAIL_MESSAGE


def test_rf_gr_4_other_save_errors_are_passed_on(seeded, service, campania):
    with patch.object(service.dao, "save_installer", side_effect=DataPersistenceError()):
        error = refused(seeded, service, campania, DataPersistenceError, data())

    assert error.status == 500
