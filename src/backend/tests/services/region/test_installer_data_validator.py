"""Issue #35: `InstallerDataValidator`, the checks of the form of UC_GR_4 (flows 4.a and 4.b).

The test frames are in `test_installer_registration_service.py`; these tests cover the limits
of each rule, with a mocked DAO.
"""

from unittest.mock import create_autospec

import pytest

from dao.region_dao_interface import RegionDAOInterface
from errors import DatabaseConnectionError, InvalidDataError
from services.region.installer_data_validator import (
    CERTIFIED_EMAIL_FORMAT_MESSAGE,
    CERTIFIED_EMAIL_TOO_LONG_MESSAGE,
    CONTACT_PERSON_TOO_LONG_MESSAGE,
    DUPLICATE_VAT_NUMBER_MESSAGE,
    INVALID_FIELDS_MESSAGE,
    OPERATING_AREA_MISSING_MESSAGE,
    OPERATING_AREAS,
    VAT_NUMBER_FORMAT_MESSAGE,
    VAT_NUMBER_MISSING_MESSAGE,
    InstallerDataValidator,
)


@pytest.fixture
def dao():
    return create_autospec(RegionDAOInterface, instance=True)


@pytest.fixture
def validator(dao):
    return InstallerDataValidator(dao)


def data(**changes):
    installer_data = {
        "company_name": "SoleSud S.r.l.",
        "vat_number": "05218790652",
        "certified_email": "solesud@pec.it",
        "contact_person": "Vincenzo Esposito",
        "operating_area": "Salerno",
    }
    return installer_data | changes


def invalid(validator, installer_data):
    with pytest.raises(InvalidDataError) as caught:
        validator.validate_installer_data(installer_data)
    return caught.value


def test_rf_gr_4_valid_data_pass(validator):
    validator.validate_installer_data(data())


def test_rf_gr_4_255_characters_are_accepted(validator):
    validator.validate_installer_data(
        data(
            company_name="S" * 255, contact_person="V" * 255, certified_email="a" * 242 + "@pec.it"
        )
    )


@pytest.mark.parametrize("area", OPERATING_AREAS)
def test_rf_gr_4_the_region_and_each_province_are_accepted(validator, area):
    validator.validate_installer_data(data(operating_area=area))


def test_rf_gr_4_the_areas_are_campania_and_its_five_provinces():
    assert OPERATING_AREAS == ("Campania", "Avellino", "Benevento", "Caserta", "Napoli", "Salerno")


@pytest.mark.parametrize(
    "area", ["Provincia di Salerno", "salerno", "Roma", "Lazio", "", 5, ["Napoli"]]
)
def test_rf_gr_4_any_other_area_is_refused(validator, area):
    error = invalid(validator, data(operating_area=area))

    assert error.fields == ["operating_area"]
    assert error.message == OPERATING_AREA_MISSING_MESSAGE


@pytest.mark.parametrize("vat_number", ["0521879065", "052187906521", "05218 79065", "٠٥٢١٨٧٩٠٦٥٢"])
def test_rf_gr_4_vat_number_must_be_11_ascii_digits(validator, vat_number):
    error = invalid(validator, data(vat_number=vat_number))

    assert error.fields == ["vat_number"]
    assert error.message == VAT_NUMBER_FORMAT_MESSAGE


def test_rf_gr_4_vat_number_that_is_not_text_is_missing(validator):
    error = invalid(validator, data(vat_number=5218790652))

    assert error.fields == ["vat_number"]
    assert error.message == VAT_NUMBER_MISSING_MESSAGE


@pytest.mark.parametrize(
    "pec", ["solesud@pec", "@pec.it", "solesud@", "sole sud@pec.it", "a@b@c.it"]
)
def test_rf_gr_4_pec_needs_text_at_domain_and_extension(validator, pec):
    error = invalid(validator, data(certified_email=pec))

    assert error.fields == ["certified_email"]
    assert error.message == CERTIFIED_EMAIL_FORMAT_MESSAGE


def test_rf_gr_4_pec_of_256_characters_is_too_long(validator):
    error = invalid(validator, data(certified_email="a" * 249 + "@pec.it"))

    assert error.fields == ["certified_email"]
    assert error.message == CERTIFIED_EMAIL_TOO_LONG_MESSAGE


def test_rf_gr_4_contact_person_of_256_characters_is_too_long(validator):
    error = invalid(validator, data(contact_person="V" * 256))

    assert error.fields == ["contact_person"]
    assert error.message == CONTACT_PERSON_TOO_LONG_MESSAGE


def test_rf_gr_4_two_invalid_fields_get_the_general_message(validator):
    error = invalid(validator, data(company_name="", certified_email="solesud.pec.it"))

    assert error.fields == ["company_name", "certified_email"]
    assert error.message == INVALID_FIELDS_MESSAGE


def test_rf_gr_4_missing_keys_are_missing_fields(validator):
    error = invalid(validator, {})

    assert error.fields == [
        "company_name",
        "vat_number",
        "certified_email",
        "contact_person",
        "operating_area",
    ]


def test_rf_gr_4_free_vat_number_passes(validator, dao):
    dao.vat_number_exists.return_value = False

    validator.check_vat_number("05218790652")

    dao.vat_number_exists.assert_called_once_with("05218790652")


def test_rf_gr_4_registered_vat_number_is_invalid_data(validator, dao):
    dao.vat_number_exists.return_value = True

    with pytest.raises(InvalidDataError) as caught:
        validator.check_vat_number("07345120631")

    assert caught.value.status == 400
    assert caught.value.fields == ["vat_number"]
    assert caught.value.message == DUPLICATE_VAT_NUMBER_MESSAGE


def test_rf_gr_4_database_error_of_the_vat_check_is_passed_on(validator, dao):
    dao.vat_number_exists.side_effect = DatabaseConnectionError()

    with pytest.raises(DatabaseConnectionError):
        validator.check_vat_number("05218790652")
