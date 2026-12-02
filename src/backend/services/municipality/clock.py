"""The date of today for the Municipality Management subsystem (`docs/conventions.md` 3.3)."""

import datetime
from collections.abc import Callable
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")
"""Time zone of the municipalities: Render runs in UTC, the users in Italy."""

Clock = Callable[[], datetime.date]
"""A function that returns the date of today; the tests pass one with a fixed date."""


def today_in_rome() -> datetime.date:
    """Return the date of today in Europe/Rome, whatever the time zone of the server."""
    return datetime.datetime.now(ROME).date()
