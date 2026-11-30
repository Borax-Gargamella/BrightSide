"""Credentials of every account (SDD 3.2.2: `UserController` manages `Credentials`)."""

from dao.user_dao_interface import UserDAOInterface
from models.credentials import Credentials, Role
from services.user.credentials_manager import CredentialsManager


class UserController:
    """Creates and deletes the credentials of the accounts of the other subsystems.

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
        if password is None:
            password = self.credentials_manager.generate_password()
        password_hash = self.credentials_manager.hash_password(password)
        credentials = self.dao.save_credentials(username, password_hash, role)
        return credentials, password

    def delete_credentials(self, credentials_id: int) -> None:
        """Delete some credentials, for example when the profile could not be saved."""
        self.dao.delete_credentials(credentials_id)

    def username_exists(self, username: str) -> bool:
        """Tell whether some credentials already use this username."""
        return self.dao.find_credentials(username) is not None
