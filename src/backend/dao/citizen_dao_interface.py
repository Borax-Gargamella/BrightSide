"""Persistence interface of the Citizen Management subsystem (GCI)."""

from abc import ABC


class CitizenDAOInterface(ABC):  # noqa: B024  (feature issues add the abstract methods)
    """Operations of `CitizenController` on its entities.

    Entities (SDD 3.2.2): `Citizen`, `Property`, `EnergySheet`, `Enrollment`.
    Empty for now: each feature issue adds its methods here and in `CitizenDAO`.
    """
