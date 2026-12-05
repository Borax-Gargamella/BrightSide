"""Helpers shared by every DAO."""

import contextlib
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, scoped_session

from errors import DatabaseConnectionError, DataPersistenceError
from extensions import db


@contextmanager
def transaction(
    session: Session | scoped_session | None = None,
) -> Iterator[Session | scoped_session]:
    """Run a block of writes as one transaction.

    The block is committed when it ends normally. On any error the transaction is rolled
    back; database errors are raised again as `DataPersistenceError`, so that the client
    gets "Errore di sistema, riprovare più tardi" (`docs/conventions.md` section 4.1).

    Args:
        session: The session to use; the Flask-SQLAlchemy `db.session` when None.

    Yields:
        The session, to add or change objects on.

    Raises:
        DataPersistenceError: The database refused the writes or the commit.
    """
    session = session if session is not None else db.session
    try:
        yield session
        session.commit()
    except SQLAlchemyError as error:
        session.rollback()
        raise DataPersistenceError() from error
    except Exception:
        session.rollback()
        raise


@contextmanager
def reading(session: Session | scoped_session | None = None) -> Iterator[None]:
    """Run a block of reads that the user waits for (UC_GI_1, flow 2.b1).

    Any database error, a lost connection or a failed retrieval, is raised again as
    `DatabaseConnectionError`, so that the client gets "Impossibile connettersi al
    database, riprovare più tardi". The failed read is rolled back first; a connection
    that is gone may refuse that too.

    Args:
        session: The session the block reads with; the Flask-SQLAlchemy `db.session` when
            None.

    Raises:
        DatabaseConnectionError: The database could not be read.
    """
    session = session if session is not None else db.session
    try:
        yield
    except SQLAlchemyError as error:
        with contextlib.suppress(SQLAlchemyError):
            session.rollback()
        raise DatabaseConnectionError() from error
