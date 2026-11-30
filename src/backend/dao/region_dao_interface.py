"""Persistence interface of the Region Management subsystem (GR)."""

from abc import ABC


class RegionDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `RegionController` on its entities.

    Entities (SDD 3.2.2): `Municipality`, `Installer`.
    Empty for now: each feature issue adds its methods here and in `RegionDAO`.
    """
