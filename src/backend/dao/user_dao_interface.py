"""Persistence interface of the User Management subsystem (GU)."""

from abc import ABC


class UserDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `UserController` on its entities.

    Entities (SDD 3.2.2): `Credentials`.
    Empty for now: each feature issue adds its methods here and in `UserDAO`.
    """
