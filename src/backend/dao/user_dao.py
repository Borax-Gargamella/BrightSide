"""SQLAlchemy implementation of `UserDAOInterface`."""

import contextlib

from sqlalchemy import func, select
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, scoped_session

from dao.base import transaction
from dao.user_dao_interface import UserDAOInterface
from errors import DatabaseConnectionError, DataPersistenceError
from extensions import db
from models.citizen import Citizen
from models.credentials import Credentials, Role
from models.installer import Installer
from models.municipality import Municipality
from models.region import Region

_CONNECTION_ERRORS = (OperationalError, InterfaceError)
"""Errors of a database that cannot be reached: `DatabaseConnectionError` (503)."""

# Profile table of each role; the admin has credentials only.
_PROFILE_BY_ROLE = {
    Role.CITIZEN: Citizen,
    Role.MUNICIPALITY: Municipality,
    Role.INSTALLER: Installer,
    Role.REGION: Region,
}


class UserDAO(UserDAOInterface):
    """Database access of the User Management subsystem.

    Entities (SDD 3.2.2): `Credentials`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session

    def find_credentials(self, username: str) -> Credentials | None:
        """Return the credentials with this username, ignoring upper and lower case, or None."""
        query = select(Credentials).where(func.lower(Credentials.username) == username.lower())
        try:
            return self.session.scalars(query).one_or_none()
        except (OperationalError, InterfaceError) as error:
            # A database that cannot be reached (issue #35): roll back the failed query,
            # which a connection that is gone may refuse too.
            with contextlib.suppress(SQLAlchemyError):
                self.session.rollback()
            raise DatabaseConnectionError() from error

    def find_profile_id(self, credentials_id: int, role: Role) -> int | None:
        """Return the id of the profile linked to the credentials, or None."""
        profile = _PROFILE_BY_ROLE.get(role)
        if profile is None:
            return None
        return self.session.scalars(
            select(profile.id).where(profile.credentials_id == credentials_id)
        ).one_or_none()

    def find_citizen_summary(self, citizen_id: int) -> dict | None:
        """Return the name, e-mail and ISEE band of a citizen, or None."""
        row = self.session.execute(
            select(Citizen.first_name, Citizen.last_name, Citizen.email, Citizen.isee_band).where(
                Citizen.id == citizen_id
            )
        ).one_or_none()
        if row is None:
            return None
        first_name, last_name, email, isee_band = row
        return {
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "isee_band": isee_band.value if isee_band is not None else None,
        }

    def save_credentials(self, username: str, password_hash: str, role: Role) -> Credentials:
        """Save new active credentials and return them with their id."""
        credentials = Credentials(username=username, password_hash=password_hash, role=role)
        with transaction(self.session) as session:
            session.add(credentials)
        return credentials

    def update_password_hash(self, credentials_id: int, password_hash: str) -> bool:
        """Replace the password hash of the credentials; False when they do not exist."""
        try:
            with transaction(self.session) as session:
                credentials = session.get(Credentials, credentials_id)
                if credentials is None:
                    return False
                credentials.password_hash = password_hash
        except DataPersistenceError as error:
            if isinstance(error.__cause__, _CONNECTION_ERRORS):
                raise DatabaseConnectionError() from error.__cause__
            raise
        except _CONNECTION_ERRORS as error:
            # The rollback of `transaction()` failed too: the connection is gone.
            raise DatabaseConnectionError() from error
        return True

    def update_active(self, credentials_id: int, active: bool) -> bool:
        """Set the `active` flag of the credentials; False when they do not exist."""
        try:
            with transaction(self.session) as session:
                credentials = session.get(Credentials, credentials_id)
                if credentials is None:
                    return False
                credentials.active = active
        except DataPersistenceError as error:
            if isinstance(error.__cause__, _CONNECTION_ERRORS):
                raise DatabaseConnectionError() from error.__cause__
            raise
        except _CONNECTION_ERRORS as error:
            # The rollback of `transaction()` failed too: the connection is gone.
            raise DatabaseConnectionError() from error
        return True
