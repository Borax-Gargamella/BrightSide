"""Persistence interface of the Installer Management subsystem (GI)."""

from abc import ABC


class InstallerDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `InstallerController` on its entities.

    Entities (SDD 3.2.2): `Offer`.
    Empty for now: each feature issue adds its methods here and in `InstallerDAO`.
    """
