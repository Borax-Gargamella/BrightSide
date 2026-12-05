"""Credentials of every account (SDD 3.2.2: `UserController` manages `Credentials`)."""

from dao.user_dao_interface import UserDAOInterface
from models.credentials import Credentials, Role
from services.user.credentials_manager import CredentialsManager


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
