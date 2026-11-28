"""Persistence interface of the Admin Management subsystem (GA)."""

from abc import ABC


class AdminDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `AdminController` on its entities.

    Entities (SDD 3.2.2): `Region`.
    Empty for now: each feature issue adds its methods here and in `AdminDAO`.
    """
