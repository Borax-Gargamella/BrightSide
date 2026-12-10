"""Credentials of every account (SDD 3.2.2: `UserController` manages `Credentials`)."""

from dao.user_dao_interface import UserDAOInterface
from errors import InvalidDataError, NotFoundError
from models.credentials import Credentials, Role
from services.user.credentials_manager import CredentialsManager

WRONG_PASSWORD_MESSAGE = "La password attuale non è corretta"
"""The current password typed to change the credentials is wrong (RF_GCI_11, issue #49)."""


class UserController:
    """Creates the credentials of the accounts of the other subsystems.

    The other subsystems reach `Credentials` only through this class (SDD 3.2.2).

    Attributes:
        dao: Persistence interface of the User Management subsystem.
        credentials_manager: Hashes and generates the passwords.
    """

    def __init__(
        self, dao: UserDAOInterface, credentials_manager: CredentialsManager | None = None
    ) -> None:
        """Create the controller.

        Args:
            dao: Where the credentials are saved.
            credentials_manager: The `CredentialsManager`; a new one when None.
        """
        self.dao = dao
        self.credentials_manager = credentials_manager or CredentialsManager()

    def create_credentials(
        self, username: str, role: Role, password: str | None = None
    ) -> tuple[Credentials, str]:
        """Save new credentials with the salted hash of the password.

        Args:
            username: The username, that is the e-mail of the account.
            role: The role of the account.
            password: The password chosen by the user; a generated one when None.

        Returns:
            The saved credentials and the password in clear text, which the caller sends to
            the user when it was generated and never stores.

        Raises:
            DataPersistenceError: The database refused the write.
        """
        credentials, password = self.new_credentials(username, role, password)
        saved = self.dao.save_credentials(username, credentials.password_hash, role)
        return saved, password

    def new_credentials(
        self, username: str, role: Role, password: str | None = None
    ) -> tuple[Credentials, str]:
        """Build active credentials with the salted hash of the password, without saving them.

        The caller saves them together with the profile of the account, in one transaction,
        so that no credentials are left without a profile.

        Args:
            username: The username, that is the e-mail of the account.
            role: The role of the account.
            password: The password chosen by the user; a generated one when None.

        Returns:
            The unsaved credentials and the password in clear text, which the caller sends to
            the user when it was generated and never stores.
        """
        if password is None:
            password = self.credentials_manager.generate_password()
        password_hash = self.credentials_manager.hash_password(password)
        credentials = Credentials(
            username=username, password_hash=password_hash, role=role, active=True
        )
        return credentials, password

    def username_exists(self, username: str) -> bool:
        """Tell whether some credentials already use this username."""
        return self.dao.find_credentials(username) is not None

    def change_username(self, credentials: Credentials, username: str) -> None:
        """Change the username of some credentials, without saving them (RF_GA_2, issue #38).

        The caller saves them together with the profile whose e-mail is the new username, in
        one transaction, so that the username always follows the e-mail.

        Args:
            credentials: The credentials of the account.
            username: The new username, that is the new e-mail of the account.
        """
        credentials.username = username

    def check_password(self, credentials: Credentials, password: str) -> bool:
        """Tell whether the password matches the credentials (RF_GCI_11, issue #49).

        Args:
            credentials: The credentials of the account.
            password: The password typed by the user; it is never logged.

        Returns:
            True when the password matches the saved hash.
        """
        return self.credentials_manager.check_password(credentials, password)

    def change_password(
        self, credentials: Credentials, current_password: str, new_password: str
    ) -> None:
        """Replace the password of some credentials, without saving them (RF_GCI_11, issue #49).

        Only the salted hash of the new password is set. The caller checks the rules of the
        new password and saves the credentials together with the profile, in one
        transaction, as with `change_username`. No password is ever logged.

        Args:
            credentials: The credentials of the account.
            current_password: The password the user typed as the current one.
            new_password: The new password, already checked by the caller.

        Raises:
            InvalidDataError: The current password is wrong (`fields ==
                ["current_password"]`); the credentials are not changed.
        """
        if not self.check_password(credentials, current_password):
            raise InvalidDataError(WRONG_PASSWORD_MESSAGE, fields=["current_password"])
        credentials.password_hash = self.credentials_manager.hash_password(new_password)

    def reset_password(self, credentials_id: int) -> str:
        """Replace the password of some credentials with a generated one (RF_GA_2, issue #38).

        Only the salted hash of the new password is saved; the old password stops working.

        Args:
            credentials_id: The id of the credentials.

        Returns:
            The new password in clear text, which the caller sends to the user once; it is
            never stored or logged.

        Raises:
            NotFoundError: No credentials have this id.
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """
        password = self.credentials_manager.generate_password()
        password_hash = self.credentials_manager.hash_password(password)
        if not self.dao.update_password_hash(credentials_id, password_hash):
            raise NotFoundError()
        return password

    def set_active(self, credentials_id: int, active: bool) -> None:
        """Enable or disable some credentials (RF_GR_3, issue #74).

        Disabled credentials can no longer log in ("Account disabilitato"); tokens already
        issued stay valid until they expire (`docs/conventions.md` section 3.4). Setting the
        value the credentials already have is not an error.

        Args:
            credentials_id: The id of the credentials.
            active: True to enable the account, False to disable it.

        Raises:
            NotFoundError: No credentials have this id.
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """
        if not self.dao.update_active(credentials_id, active):
            raise NotFoundError()
