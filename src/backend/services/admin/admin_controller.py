"""Facade of the Admin Management subsystem: the accounts of the regions (RF_GA_1)."""

import re

from dao.admin_dao import AdminDAO
from dao.admin_dao_interface import AdminDAOInterface
from dao.user_dao import UserDAO
from errors import ConflictError, DataPersistenceError, InvalidDataError
from models.credentials import Role
from models.region import Region
from services.user.user_controller import UserController

REGISTERED_MESSAGE = "Regione registrata con successo"
"""Message shown with the credentials of the new region (issue #36)."""

DUPLICATE_EMAIL_MESSAGE = "Indirizzo e-mail già registrato"
"""An e-mail already used by a region or by any account (as for the citizens, issue #13)."""

INVALID_FIELDS_MESSAGE = "Compilare tutti i campi obbligatori: nome e indirizzo e-mail valido."
"""Message when both fields are missing or invalid."""

NAME_MISSING_MESSAGE = "Inserire il nome della Regione"
NAME_TOO_LONG_MESSAGE = "Il nome della Regione può avere al massimo 255 caratteri"
EMAIL_MISSING_MESSAGE = "Inserire l'indirizzo e-mail"
EMAIL_FORMAT_MESSAGE = "Inserire un indirizzo e-mail valido, con «@» e dominio"
EMAIL_TOO_LONG_MESSAGE = "L'indirizzo e-mail può avere al massimo 255 caratteri"

MAX_LENGTH = 255
"""Longest text the `Region` columns accept (`String(255)`)."""

REGION_KEYS = ("id", "name", "email")
"""What the list of the regions shows of each one: no credentials."""

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class AdminController:
    """Entry point of the Admin Management subsystem for the endpoints.

    Attributes:
        dao: Persistence interface of the Admin Management subsystem.
        user_controller: Builds the credentials (SDD 3.2.2: `UserController` owns them).
    """

    def __init__(
        self, dao: AdminDAOInterface, user_controller: UserController | None = None
    ) -> None:
        """Create the controller.

        Args:
            dao: Where the regions are saved.
            user_controller: The `UserController` that owns the credentials; one on the
                database of the request when None.
        """
        self.dao = dao
        self.user_controller = user_controller or UserController(UserDAO())

    @classmethod
    def default(cls) -> "AdminController":
        """Return a controller on the database of the request."""
        return cls(AdminDAO(), UserController(UserDAO()))

    def create_region(self, name: object, email: object) -> dict:
        """Register a region and generate its credentials (RF_GA_1).

        The texts are saved without the spaces around them, the e-mail in lower case: it is
        the username of the region. The password is generated, saved only as its salted
        hash, and returned once in clear text, so that the admin can send it to the region;
        it is never stored or logged. The credentials and the region are saved in one
        transaction, so a failure leaves no row behind.

        Args:
            name: The name of the region, e.g. "Regione Campania"; at most 255 characters.
            email: The e-mail of the region, which becomes its username; at most 255
                characters.

        Returns:
            `{"region_id", "username", "password", "message"}`.

        Raises:
            InvalidDataError: Missing or invalid fields, listed in `fields`; when only one is
                invalid, the message says what is wrong with it.
            ConflictError: A region or another account already uses the e-mail
                (`fields == ["email"]`).
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the writes.
        """
        name = _clean(name)
        email = _clean(email)
        if isinstance(email, str):
            email = email.lower()
        _validate(name, email)
        if self._email_used(email):
            raise ConflictError(DUPLICATE_EMAIL_MESSAGE, fields=["email"])

        credentials, password = self.user_controller.new_credentials(email, Role.REGION)
        region = Region(name=name, email=email, credentials=credentials)
        try:
            saved = self.dao.save_region(region)
        except DataPersistenceError as error:
            # Another request saved the same e-mail between the check and the write.
            if self._email_used(email):
                raise ConflictError(DUPLICATE_EMAIL_MESSAGE, fields=["email"]) from error
            raise
        return {
            "region_id": saved.id,
            "username": credentials.username,
            "password": password,
            "message": REGISTERED_MESSAGE,
        }

    def list_regions(self) -> list[dict]:
        """Return every region, by name.

        Returns:
            `[{"id", "name", "email"}]`.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
        """
        return [
            {key: getattr(region, key) for key in REGION_KEYS} for region in self.dao.list_regions()
        ]

    def _email_used(self, email: str) -> bool:
        """Tell whether a region or the credentials of any account already use the e-mail."""
        return self.dao.region_email_exists(email) or self.user_controller.username_exists(email)


def _validate(name: object, email: object) -> None:
    """Check both fields; the invalid ones are reported together.

    Raises:
        InvalidDataError: Missing or invalid fields, in the order of the form.
    """
    problems = {
        field: message
        for field, message in (("name", _name_problem(name)), ("email", _email_problem(email)))
        if message is not None
    }
    if len(problems) == 1:
        ((field, message),) = problems.items()
        raise InvalidDataError(message, fields=[field])
    if problems:
        raise InvalidDataError(INVALID_FIELDS_MESSAGE, fields=list(problems))


def _name_problem(name: object) -> str | None:
    """Return the message for an invalid name, or None when it is valid."""
    if not isinstance(name, str) or not name:
        return NAME_MISSING_MESSAGE
    if len(name) > MAX_LENGTH:
        return NAME_TOO_LONG_MESSAGE
    return None


def _email_problem(email: object) -> str | None:
    """Return the message for an invalid e-mail, or None when it is valid."""
    if not isinstance(email, str) or not email:
        return EMAIL_MISSING_MESSAGE
    if len(email) > MAX_LENGTH:
        return EMAIL_TOO_LONG_MESSAGE
    if not _EMAIL.fullmatch(email):
        return EMAIL_FORMAT_MESSAGE
    return None


def _clean(value: object) -> object:
    """Return a text without the spaces around it; any other value as it is."""
    return value.strip() if isinstance(value, str) else value
