"""SQLAlchemy implementation of `RegionDAOInterface`."""

import contextlib

from sqlalchemy import func, select
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session, scoped_session

from dao.base import reading, transaction
from dao.region_dao_interface import RegionDAOInterface
from errors import DatabaseConnectionError, DataPersistenceError
from extensions import db
from models.installer import Installer
from models.municipality import Municipality

_CONNECTION_ERRORS = (OperationalError, InterfaceError)
"""Errors of a database that cannot be reached, or that dropped the connection.

UC_GR_4 (flow 4.c1) reports them with `DatabaseConnectionError` (503), not with the
`DataPersistenceError` (500) of `transaction()`.
"""


class RegionDAO(RegionDAOInterface):
    """Database access of the Region Management subsystem.

    Entities (SDD 3.2.2): `Municipality`, `Installer`.

    Attributes:
        session: The SQLAlchemy session used for every query.
    """

    def __init__(self, session: Session | scoped_session | None = None) -> None:
        """Create the DAO.

        Args:
            session: The session to use; the Flask-SQLAlchemy `db.session` when None.
        """
        self.session = session if session is not None else db.session

    def get_authenticated_municipality(self, municipality_id: int) -> Municipality | None:
        """Return the municipality with this id, or None."""
        return self.session.get(Municipality, municipality_id)

    def list_municipalities(self, region_id: int | None = None) -> list[Municipality]:
        """Return the municipalities (of the region, if given), by name ignoring case, then id."""
        query = select(Municipality)
        if region_id is not None:
            query = query.where(Municipality.region_id == region_id)
        query = query.order_by(func.lower(Municipality.name), Municipality.id)
        try:
            return list(self.session.scalars(query))
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def municipality_exists(self, name: str, province: str) -> bool:
        """Tell whether a municipality has this name (ignoring case) and province."""
        query = (
            select(Municipality.id)
            .where(
                func.lower(Municipality.name) == func.lower(name),
                Municipality.province == province,
            )
            .limit(1)
        )
        try:
            return self.session.scalar(query) is not None
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def save_municipality(self, municipality: Municipality) -> Municipality:
        """Save the municipality and its credentials in one transaction and return it."""
        try:
            with transaction(self.session) as session:
                session.add(municipality)
        except DataPersistenceError as error:
            if isinstance(error.__cause__, _CONNECTION_ERRORS):
                raise DatabaseConnectionError() from error.__cause__
            raise
        except _CONNECTION_ERRORS as error:
            # The rollback of `transaction()` failed too: the connection is gone.
            raise DatabaseConnectionError() from error
        return municipality

    def update_municipality(self, municipality: Municipality) -> Municipality:
        """Save the changes of the municipality and its credentials in one transaction."""
        try:
            with transaction(self.session) as session:
                session.add(municipality)
        except DataPersistenceError as error:
            if isinstance(error.__cause__, _CONNECTION_ERRORS):
                raise DatabaseConnectionError() from error.__cause__
            raise
        except _CONNECTION_ERRORS as error:
            # The rollback of `transaction()` failed too: the connection is gone.
            raise DatabaseConnectionError() from error
        return municipality

    def vat_number_exists(self, vat_number: str) -> bool:
        """Tell whether an installer already has this VAT number."""
        query = select(Installer.id).where(Installer.vat_number == vat_number).limit(1)
        try:
            return self.session.scalar(query) is not None
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def save_installer(self, installer: Installer) -> Installer:
        """Save the installer and its credentials in one transaction and return it."""
        try:
            with transaction(self.session) as session:
                session.add(installer)
        except DataPersistenceError as error:
            if isinstance(error.__cause__, _CONNECTION_ERRORS):
                raise DatabaseConnectionError() from error.__cause__
            raise
        except _CONNECTION_ERRORS as error:
            # The rollback of `transaction()` failed too: the connection is gone.
            raise DatabaseConnectionError() from error
        return installer

    def list_installers(self, region_id: int) -> list[Installer]:
        """Return the installers of the region, by company name (ignoring case), then by id."""
        query = (
            select(Installer)
            .where(Installer.region_id == region_id)
            .order_by(func.lower(Installer.company_name), Installer.id)
        )
        try:
            return list(self.session.scalars(query))
        except _CONNECTION_ERRORS as error:
            self._rollback_quietly()
            raise DatabaseConnectionError() from error

    def get_installer(self, installer_id: int) -> Installer | None:
        """Return the installer with this id, or None."""
        with reading(self.session):
            return self.session.get(Installer, installer_id)

    def _rollback_quietly(self) -> None:
        """Roll back the failed query; a connection that is gone may refuse that too."""
        with contextlib.suppress(SQLAlchemyError):
            self.session.rollback()
