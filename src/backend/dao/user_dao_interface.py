"""Persistence interface of the User Management subsystem (GU)."""

from abc import ABC, abstractmethod

from models.credentials import Credentials, Role


class UserDAOInterface(ABC):
    """Operations of `UserController` on its entities.

    Entities (SDD 3.2.2): `Credentials`.
    Each feature issue adds its methods here and in `UserDAO`.
    """

    @abstractmethod
    def find_credentials(self, username: str) -> Credentials | None:
        """Return the credentials with this username, ignoring upper and lower case.

        Args:
            username: The username, that is the e-mail of the account.

        Returns:
            The credentials, or None when no account has this username.

        Raises:
            DatabaseConnectionError: The database cannot be reached (issue #35).
        """

    @abstractmethod
    def find_profile_id(self, credentials_id: int, role: Role) -> int | None:
        """Return the id of the profile linked to some credentials.

        Read-only exception to the ownership rule (`docs/conventions.md` section 1.1): the
        profiles belong to other subsystems, but login needs only their id.

        Args:
            credentials_id: The id of the credentials.
            role: The role of the credentials; it tells which profile table to read.

        Returns:
            The id of the Citizen, Municipality, Installer or Region row; None for the admin,
            who has no profile, or when the profile is missing.
        """

    @abstractmethod
    def find_citizen_summary(self, citizen_id: int) -> dict | None:
        """Return what the app's profile card shows about a citizen.

        Read-only, like `find_profile_id` (`docs/conventions.md` section 1.1).

        Args:
            citizen_id: The id of the citizen, the `user_id` of the token.

        Returns:
            `{"first_name", "last_name", "email", "isee_band"}`, with `isee_band` as the name
            of the `IseeBand` or None, or None when no citizen has this id.
        """

    @abstractmethod
    def save_credentials(self, username: str, password_hash: str, role: Role) -> Credentials:
        """Save new active credentials.

        Args:
            username: The username, that is the e-mail of the account.
            password_hash: The salted hash of the password, never the password.
            role: The role of the account.

        Returns:
            The saved credentials, with their id.

        Raises:
            DataPersistenceError: The database refused the write, for example because the
                username is already used.
        """

    @abstractmethod
    def update_password_hash(self, credentials_id: int, password_hash: str) -> bool:
        """Replace the password hash of some credentials (RF_GA_2, issue #38).

        Args:
            credentials_id: The id of the credentials.
            password_hash: The salted hash of the new password, never the password.

        Returns:
            True when the hash was saved; False when no credentials have this id.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """

    @abstractmethod
    def update_active(self, credentials_id: int, active: bool) -> bool:
        """Enable or disable some credentials (RF_GR_3, issue #74).

        Disabled credentials can no longer log in; nothing else of the account changes.

        Args:
            credentials_id: The id of the credentials.
            active: True to enable the account, False to disable it.

        Returns:
            True when the flag was saved, also when it already had this value; False when no
            credentials have this id.

        Raises:
            DatabaseConnectionError: The database cannot be reached.
            DataPersistenceError: The database refused the write.
        """
