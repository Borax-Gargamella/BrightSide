"""SQLAlchemy implementation of `AdminDAOInterface`."""

import contextlib

from sqlalchemy import func, select
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, scoped_session

from dao.admin_dao_interface import AdminDAOInterface
from dao.base import transaction
from errors import DatabaseConnectionError, DataPersistenceError
from extensions import db
from models.region import Region

_CONNECTION_ERRORS = (OperationalError, InterfaceError)
"""Errors of a database that cannot be reached, or that dropped the connection.

As in `RegionDAO` (issue #35), they become `DatabaseConnectionError` (503), not the
`DataPersistenceError` (500) of `transaction()`.
"""


class AdminDAO(AdminDAOInterface):
    """Database access of the Admin Management subsystem.

    Entities (SDD 3.2.2): `Region`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session

    def region_email_exists(self, email: str) -> bool:
        """Tell whether a region with this e-mail is already registered, ignoring case."""
        query = select(Region.id).where(func.lower(Region.email) == email.lower()).limit(1)
        try:
            return self.session.scalar(query) is not None
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def save_region(self, region: Region) -> Region:
        """Save the region and its credentials in one transaction and return it."""
        try:
            with transaction(self.session) as session:
                session.add(region)
        except DataPersistenceError as error:
            if isinstance(error.__cause__, _CONNECTION_ERRORS):
                raise DatabaseConnectionError() from error.__cause__
            raise
        except _CONNECTION_ERRORS as error:
            # The rollback of `transaction()` failed too: the connection is gone.
            raise DatabaseConnectionError() from error
        return region

    def list_regions(self) -> list[Region]:
        """Return every region, by name (ignoring case), then by id."""
        query = select(Region).order_by(func.lower(Region.name), Region.id)
        try:
            return list(self.session.scalars(query))
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def get_region(self, region_id: int) -> Region | None:
        """Return the region with this id and its credentials, or None.

        The credentials are loaded in the same query, so the callers that read them
        cannot start a second query outside the connection-error handling.
        """
        try:
            return self.session.get(Region, region_id, options=[joinedload(Region.credentials)])
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def _rollback_quietly(self) -> None:
        """Roll back the failed query; a connection that is gone may refuse that too."""
        with contextlib.suppress(SQLAlchemyError):
            self.session.rollback()
