"""Checks of the installer registration form (UC_GR_4, step 4; `docs/conventions.md` 2.3)."""

import re

from dao.region_dao_interface import RegionDAOInterface
from errors import InvalidDataError

MAX_LENGTH = 255
"""Longest text the `Installer` columns accept (`String(255)`; test plan TC_GR_4_2)."""

OPERATING_AREAS = ("Campania", "Avellino", "Benevento", "Caserta", "Napoli", "Salerno")
"""The whole region or one of its provinces (`docs/conventions.md` 2.2, issue #35)."""

DUPLICATE_VAT_NUMBER_MESSAGE = "Attenzione: Partita IVA già registrata nel sistema"
"""Message of flow 4.a2 (RAD)."""

INVALID_FIELDS_MESSAGE = (
    "Compilare tutti i campi obbligatori: Partita IVA di 11 cifre e PEC aziendale con «@» "
    "e dominio."
)
"""Message of flow 4.b2 when more than one field is missing or invalid."""

COMPANY_NAME_MISSING_MESSAGE = "Inserire il nome dell'azienda"
COMPANY_NAME_TOO_LONG_MESSAGE = "Il nome dell'azienda può avere al massimo 255 caratteri"
VAT_NUMBER_MISSING_MESSAGE = "Inserire la Partita IVA"
VAT_NUMBER_FORMAT_MESSAGE = "La Partita IVA deve avere 11 cifre"
CERTIFIED_EMAIL_MISSING_MESSAGE = "Inserire la PEC aziendale"
CERTIFIED_EMAIL_FORMAT_MESSAGE = "Inserire una PEC aziendale valida, con «@» e dominio"
CERTIFIED_EMAIL_TOO_LONG_MESSAGE = "La PEC aziendale può avere al massimo 255 caratteri"
CONTACT_PERSON_MISSING_MESSAGE = "Inserire il referente"
CONTACT_PERSON_TOO_LONG_MESSAGE = "Il referente può avere al massimo 255 caratteri"
OPERATING_AREA_MISSING_MESSAGE = "Selezionare l'area operativa"

FIELDS = ("company_name", "vat_number", "certified_email", "contact_person", "operating_area")
"""Keys of `installer_data`, in the order of the form."""

_VAT_NUMBER = re.compile(r"[0-9]{11}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class InstallerDataValidator:
    """Checks that the data of an installer are complete, well formed and not a duplicate.

    Attributes:
        dao: Persistence interface of the Region Management subsystem, for the VAT numbers.
    """

    def __init__(self, dao: RegionDAOInterface) -> None:
        """Create the validator.

        Args:
            dao: Where the installers are saved.
        """
        self.dao = dao

    def validate_installer_data(self, installer_data: dict) -> None:
        """Check every field of the form; the invalid ones are reported together (flow 4.b2).

        Args:
            installer_data: `company_name`, `vat_number`, `certified_email`,
                `contact_person` and `operating_area`, without the spaces around them.

        Raises:
            InvalidDataError: Missing or invalid fields, listed in `fields` in the order of the
                form; when only one field is invalid, the message says what is wrong with it.
        """
        problems = {
            field: message
            for field in FIELDS
            if (message := _problem(field, installer_data.get(field))) is not None
        }
        if len(problems) == 1:
            ((field, message),) = problems.items()
            raise InvalidDataError(message, fields=[field])
        if problems:
            raise InvalidDataError(INVALID_FIELDS_MESSAGE, fields=list(problems))

    def check_vat_number(self, vat_number: str) -> None:
        """Check that no installer has this VAT number yet (flow 4.a1).

        Args:
            vat_number: A valid VAT number, 11 digits.

        Raises:
            InvalidDataError: The VAT number is already registered (`fields == ["vat_number"]`,
                flow 4.a2; test plan TC_GR_4_5).
            DatabaseConnectionError: The database cannot be reached (flow 4.c1).
        """
        if self.dao.vat_number_exists(vat_number):
            raise InvalidDataError(DUPLICATE_VAT_NUMBER_MESSAGE, fields=["vat_number"])


def _problem(field: str, value: object) -> str | None:
    """Return the message for an invalid value of [field], or None when it is valid."""
    if not isinstance(value, str) or not value:
        return _MISSING[field]
    if field == "vat_number" and not _VAT_NUMBER.fullmatch(value):
        return VAT_NUMBER_FORMAT_MESSAGE
    if field == "certified_email" and not _EMAIL.fullmatch(value):
        return CERTIFIED_EMAIL_FORMAT_MESSAGE
    if field == "operating_area" and value not in OPERATING_AREAS:
        return OPERATING_AREA_MISSING_MESSAGE
    if len(value) > MAX_LENGTH:
        return _TOO_LONG[field]
    return None


_MISSING = {
    "company_name": COMPANY_NAME_MISSING_MESSAGE,
    "vat_number": VAT_NUMBER_MISSING_MESSAGE,
    "certified_email": CERTIFIED_EMAIL_MISSING_MESSAGE,
    "contact_person": CONTACT_PERSON_MISSING_MESSAGE,
    "operating_area": OPERATING_AREA_MISSING_MESSAGE,
}

_TOO_LONG = {
    "company_name": COMPANY_NAME_TOO_LONG_MESSAGE,
    "certified_email": CERTIFIED_EMAIL_TOO_LONG_MESSAGE,
    "contact_person": CONTACT_PERSON_TOO_LONG_MESSAGE,
}
