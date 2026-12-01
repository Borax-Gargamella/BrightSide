"""Checks of the campaign data (UC_GCO_1, SD_GCO_1 step 4)."""

import datetime
import re

from errors import InconsistentDatesError, InvalidDataError
from services.municipality.clock import Clock, today_in_rome

NAME_MAX_LENGTH = 255
"""Longest name the `Campaign.name` column accepts (test plan, TC_GCO_1_13)."""

MIN_ENROLLMENTS_MAX = 2_147_483_647
"""Largest value of the PostgreSQL `INTEGER` column `Campaign.min_enrollments`."""

ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
"""The only text form of a date the API accepts: `YYYY-MM-DD` (`docs/conventions.md` 3.3)."""

FIELDS = ("name", "opening_date", "closing_date", "min_enrollments", "package_ids")
"""Keys of `campaign_data`, in the order of the form."""

# Messages of docs/conventions.md 4.2 (UC_GCO_1): one per field when only that field is
# invalid; the two date messages and FIELDS_MESSAGE are those of the web UI spec.
NAME_MISSING_MESSAGE = "Inserire il nome della campagna"
NAME_TOO_LONG_MESSAGE = "Il nome della campagna può avere al massimo 255 caratteri"
OPENING_DATE_MESSAGE = "Inserire una data di apertura valida"
CLOSING_DATE_MESSAGE = "Inserire una data di chiusura valida"
MIN_ENROLLMENTS_MISSING_MESSAGE = "Inserire la soglia minima di adesioni come numero intero"
MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE = "La soglia minima di adesioni deve essere maggiore di zero"
MIN_ENROLLMENTS_TOO_LARGE_MESSAGE = "La soglia minima di adesioni può essere al massimo 2147483647"
PACKAGES_MISSING_MESSAGE = "Selezionare almeno un pacchetto ammesso"
PACKAGE_INVALID_MESSAGE = "Pacchetto non valido, selezionare tra i pacchetti disponibili"
OPENING_BEFORE_TODAY_MESSAGE = (
    "Date di validità non coerenti. La Data di Apertura non può precedere la data odierna."
)
CLOSING_BEFORE_OPENING_MESSAGE = (
    "Date di validità non coerenti. La Data di Chiusura non può precedere la Data di Apertura."
)
FIELDS_MESSAGE = (
    "Compilare tutti i campi obbligatori, inserire una soglia > 0 "
    "e selezionare almeno un pacchetto."
)
"""Message for more than one invalid field (web UI spec, page 5)."""


class CampaignValidator:
    """Checks the data of a new campaign before it is saved.

    Attributes:
        clock: Returns the date of today in Europe/Rome.
    """

    def __init__(self, clock: Clock = today_in_rome) -> None:
        """Create the validator.

        Args:
            clock: Returns the date of today; the tests pass one with a fixed date.
        """
        self.clock = clock

    def validate_campaign_data(self, campaign_data: dict) -> None:
        """Check the campaign data (note of SD_GCO_1).

        Every field is checked first, and all the invalid ones are reported together; the
        dates are compared only when every field is valid.

        Args:
            campaign_data: `name` (text), `opening_date` and `closing_date` (dates or ISO
                text `YYYY-MM-DD`), `min_enrollments` (integer) and `package_ids` (list of
                integers), as sent by the client.

        Raises:
            InvalidDataError: Missing or invalid fields, listed in `fields` (flow 4.b1): an
                empty name or one over 255 characters, a missing or malformed date, a
                minimum number of enrollments that is not an integer greater than zero, no
                package, or package ids that are not distinct integers.
            InconsistentDatesError: An opening date before today, or a closing date before
                the opening date (flow 4.a1); `fields` holds both dates.
        """
        messages: dict[str, str] = {}
        name = campaign_data.get("name")
        name = name.strip() if isinstance(name, str) else ""
        if not name:
            messages["name"] = NAME_MISSING_MESSAGE
        elif len(name) > NAME_MAX_LENGTH:
            messages["name"] = NAME_TOO_LONG_MESSAGE
        opening_date = parse_date(campaign_data.get("opening_date"))
        if opening_date is None:
            messages["opening_date"] = OPENING_DATE_MESSAGE
        closing_date = parse_date(campaign_data.get("closing_date"))
        if closing_date is None:
            messages["closing_date"] = CLOSING_DATE_MESSAGE
        min_enrollments = campaign_data.get("min_enrollments")
        if not _is_integer(min_enrollments):
            messages["min_enrollments"] = MIN_ENROLLMENTS_MISSING_MESSAGE
        elif min_enrollments <= 0:
            messages["min_enrollments"] = MIN_ENROLLMENTS_NOT_POSITIVE_MESSAGE
        elif min_enrollments > MIN_ENROLLMENTS_MAX:
            messages["min_enrollments"] = MIN_ENROLLMENTS_TOO_LARGE_MESSAGE
        package_ids = campaign_data.get("package_ids")
        if not package_ids:
            messages["package_ids"] = PACKAGES_MISSING_MESSAGE
        elif not _are_package_ids(package_ids):
            messages["package_ids"] = PACKAGE_INVALID_MESSAGE
        if messages:
            fields = [field for field in FIELDS if field in messages]
            message = messages[fields[0]] if len(fields) == 1 else FIELDS_MESSAGE
            raise InvalidDataError(message, fields=fields)

        dates = ["opening_date", "closing_date"]
        if opening_date < self.clock():
            raise InconsistentDatesError(OPENING_BEFORE_TODAY_MESSAGE, fields=dates)
        if closing_date < opening_date:
            raise InconsistentDatesError(CLOSING_BEFORE_OPENING_MESSAGE, fields=dates)


def parse_date(value: object) -> datetime.date | None:
    """Return the date of a `date` or of a text `YYYY-MM-DD`; None when it is neither.

    The text must be exactly `YYYY-MM-DD`: no spaces, no missing leading zeros, none of
    the other ISO 8601 forms that `date.fromisoformat` accepts (`20261201`, `2026-W48-2`).
    """
    if isinstance(value, datetime.datetime):
        return None
    if isinstance(value, datetime.date):
        return value
    if not isinstance(value, str) or ISO_DATE.fullmatch(value) is None:
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def _is_integer(value: object) -> bool:
    """Tell whether the value is an integer; `True` and `False` are not."""
    return isinstance(value, int) and not isinstance(value, bool)


def _are_package_ids(value: object) -> bool:
    """Tell whether the value is a list of distinct integers."""
    return (
        isinstance(value, list)
        and all(_is_integer(item) for item in value)
        and len(set(value)) == len(value)
    )
