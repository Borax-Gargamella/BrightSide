"""Persistence interface of the Municipality Management subsystem (GCO)."""

from abc import ABC


class MunicipalityDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `MunicipalityController` on its entities.

    Entities (SDD 3.2.2): `Campaign`, `Lot`, `Package`.
    Empty for now: each feature issue adds its methods here and in `MunicipalityDAO`.
    """
