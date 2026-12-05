"""Checks on the data of an offer (UC_GI_2, step 4; issue #47)."""

import datetime
import math

from errors import ConflictError, InvalidDataError
from models.lot import Lot

DEADLINE_PASSED_MESSAGE = "Il termine per la presentazione delle offerte è scaduto"
"""Message of UC_GI_2 flows 2.b1 and 4.b1."""


class OfferValidator:
    """Checks the fields of an offer and the offer deadline of its lot."""

    def validate_offer(self, offer_data: dict, lot: Lot, now: datetime.datetime) -> None:
        """Check an offer before it is saved (UC_GI_2, step 4).

        The fields are checked first (flow 4.a1), all at once, then the deadline (flow 4.b1).
        The deadline `lot.offers_closing_date` is a date: offers are accepted until the end of
        that day.

        Args:
            offer_data: `{"price_per_kwp", "warranty_years", "installation_days"}`.
                `price_per_kwp` must be a number > 0; `warranty_years` and
                `installation_days` whole numbers > 0.
            lot: The lot the offer is for.
            now: The current date and time, in the Europe/Rome time zone
                (`docs/conventions.md` 3.3).

        Raises:
            InvalidDataError: A field is missing, not a number or ≤ 0; every wrong field is
                in `fields`, in the order above.
            ConflictError: The offer deadline has passed (`DEADLINE_PASSED_MESSAGE`).
        """
        invalid = []
        if not _is_positive_number(offer_data.get("price_per_kwp")):
            invalid.append("price_per_kwp")
        for field in ("warranty_years", "installation_days"):
            if not _is_positive_whole_number(offer_data.get(field)):
                invalid.append(field)
        if invalid:
            raise InvalidDataError(fields=invalid)

        if now.date() > lot.offers_closing_date:
            raise ConflictError(DEADLINE_PASSED_MESSAGE)


def _is_positive_number(value: object) -> bool:
    """Tell whether the value is a finite number greater than zero (not a bool or text)."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    return math.isfinite(value) and value > 0


def _is_positive_whole_number(value: object) -> bool:
    """Tell whether the value is a whole number greater than zero (10 or 10.0, not 10.5)."""
    return _is_positive_number(value) and float(value).is_integer()
