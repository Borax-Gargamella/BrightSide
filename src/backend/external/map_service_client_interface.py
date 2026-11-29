"""Interface of the map service connector (`docs/conventions.md` section 1.2, `RNF_IN_4`)."""

from abc import ABC, abstractmethod


class MapServiceClientInterface(ABC):
    """Geocoding of addresses with the map service (`RNF_IN_1`, UC_GI_1)."""

    @abstractmethod
    def geocode(self, address: str, municipality: str) -> tuple[float, float]:
        """Return the coordinates of an address in Italy.

        Args:
            address: Street and house number, for example "Via Roma 10".
            municipality: Name of the municipality, for example "Cicciano".

        Returns:
            The latitude and the longitude, in decimal degrees.

        Raises:
            InvalidDataError: The address or the municipality is empty or too long (on
                field `address` or `municipality`), or the map service finds no match (on
                field `address`, message "Indirizzo non trovato").
            ExternalServiceError: The map service fails, does not answer in time, redirects,
                is busy, or returns no usable result.
        """
