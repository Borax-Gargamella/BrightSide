"""Campaigns and lots of the installer's operating area (UC_GI_1, RF_GI_1)."""

import re
import unicodedata

from errors import ForbiddenError, InvalidDataError, UnauthorizedError
from models.campaign import Campaign, CampaignStatus
from models.installer import Installer
from models.lot import Lot
from services.citizen.citizen_controller import CitizenController
from services.installer.campania_municipalities import MUNICIPALITIES
from services.municipality.municipality_controller import MunicipalityController
from services.region.region_controller import RegionController

REGION = "Campania"
"""The region of the installers; an operating area with this name covers every province."""

PROVINCES = {
    "Avellino": "AV",
    "Benevento": "BN",
    "Caserta": "CE",
    "Napoli": "NA",
    "Salerno": "SA",
}
"""Provinces of the region: name, as in `Installer.operating_area`, and the code of
`Municipality.province` (`docs/conventions.md` 2.2)."""

MAX_FILTER_LENGTH = 100
"""Longest filter quoted whole in a message; a longer one is cut."""

INVALID_FILTER_MESSAGE = (
    "Filtro non valido: «{}» non è una Provincia o un Comune della Campania. "
    "Modificare o rimuovere il filtro."
)
"""Flow 1.a2 for a filter that matches no province and no municipality of the region."""

OUTSIDE_AREA_MESSAGE = (
    "Il territorio «{}» è esterno alla tua area operativa ({}). Modificare o rimuovere il filtro."
)
"""Flow 1.a2 for a territory outside the operating area: the filter, then the area."""

CAMPAIGN_OUTSIDE_AREA_MESSAGE = "Campagna non disponibile nella tua area operativa"
"""The lots of a campaign outside the operating area, or of no campaign (issue #45)."""

CAMPAIGN_NOT_OPEN_MESSAGE = "Campagna non disponibile: non è aperta, tornare all'elenco"
"""The lots of a campaign that is scheduled or cancelled (issue #45 review)."""

VISIBLE_STATUSES = (CampaignStatus.OPEN, CampaignStatus.CLOSED)
"""Statuses whose lots are shown: an open campaign, or one that closed while the installer
was reading the list (SCD_GCO_1)."""

_PROVINCE_PREFIX = "provincia di "
_REGION_PREFIX = "regione "


class CampaignLotViewService:
    """Lists the open campaigns of the operating area and the lots of one of them.

    The operating area is `Installer.operating_area`: "Campania" for every province of the
    region, or the name of one province. A municipality of the filter is one of the 550
    municipalities of Campania in the ISTAT list (`campania_municipalities`), registered in
    BrightSide or not. The installer, campaigns and lots belong to other subsystems and are
    read through their controllers (SDD 3.2.2).

    Attributes:
        region_controller: Reads the installer.
        municipality_controller: Reads the campaigns and the lots, and updates the statuses.
        citizen_controller: Counts the enrollments of the lots.
    """

    def __init__(
        self,
        region_controller: RegionController,
        municipality_controller: MunicipalityController,
        citizen_controller: CitizenController,
    ) -> None:
        """Create the service.

        Args:
            region_controller: Facade of Region Management (installers, municipalities).
            municipality_controller: Facade of Municipality Management (campaigns, lots).
            citizen_controller: Facade of Citizen Management (enrollments).
        """
        self.region_controller = region_controller
        self.municipality_controller = municipality_controller
        self.citizen_controller = citizen_controller

    def get_operating_area(self, installer_id: int) -> dict:
        """Return the company name and the operating area of the installer (issue #45).

        The page of the campaigns shows them, so that the installer knows which territory
        the list covers.

        Args:
            installer_id: The `user_id` of the installer's token.

        Returns:
            `{"company_name", "operating_area"}`; `operating_area` as stored, for example
            "Napoli" or "Campania".

        Raises:
            UnauthorizedError: No installer has this id any more.
            DatabaseConnectionError: The database cannot be read.
        """
        installer = self._installer(installer_id)
        return {
            "company_name": installer.company_name,
            "operating_area": installer.operating_area,
        }

    def search_campaigns(self, installer_id: int, geo_filter: str | None) -> list[dict]:
        """Return the open campaigns of the operating area that match the filter (steps 1-2).

        Args:
            installer_id: The `user_id` of the installer's token.
            geo_filter: A province ("Napoli", "Provincia di Napoli"), the region
                ("Campania") or a municipality of Campania ("Ottaviano"), ignoring case,
                accents and the kind of apostrophe; empty or None for the whole operating
                area.

        Returns:
            `[{"id", "name", "municipality", "province", "closing_date", "status",
            "lot_count"}]`, by closing date and then name; empty when no open campaign
            matches (flow 2.a1). `closing_date` is ISO text, `status` the name of the
            `CampaignStatus`, `lot_count` the number of lots, open or closed.

        Raises:
            InvalidDataError: The filter matches no territory, or one outside the operating
                area (flow 1.a2, `fields == ["geo_filter"]`).
            UnauthorizedError: No installer has this id any more.
            DatabaseConnectionError: The database cannot be read (flow 2.b1).
        """
        installer = self._installer(installer_id)
        area = _area(installer.operating_area)
        text = _clean(geo_filter)
        municipality: str | None = None
        if not text:
            provinces = area
        else:
            provinces, municipality = _territory(text)
            if not set(provinces) <= set(area):
                raise InvalidDataError(
                    OUTSIDE_AREA_MESSAGE.format(text, _area_label(installer.operating_area)),
                    fields=["geo_filter"],
                )
        self.municipality_controller.update_status()
        campaigns = self.municipality_controller.list_open_campaigns_in_provinces(
            installer.region_id, sorted(provinces)
        )
        if municipality is not None:
            # Compared as the filter is: a name saved with an accent or apostrophe of
            # another kind still matches (issue #45 review).
            campaigns = [c for c in campaigns if _key(c.municipality.name) == _key(municipality)]
        return [_campaign(campaign) for campaign in campaigns]

    def get_campaign_lots(self, installer_id: int, campaign_id: int) -> dict:
        """Return a campaign of the operating area with its lots (steps 3-4).

        The positions of the lots are the coordinates saved in the database (SDD 3.3): the
        map itself is downloaded by the client from the map service.

        Args:
            installer_id: The `user_id` of the installer's token.
            campaign_id: The campaign chosen in the list.

        Returns:
            `{"campaign": {"id", "name", "municipality", "province", "closing_date",
            "status"}, "lots": [{"id", "name", "member_count", "total_power_kwp",
            "latitude", "longitude", "status", "offers_closing_date", "packages"}]}`. The
            lots are in the order they were formed; `lots` is empty for a campaign without
            lots (flow 4.a1). `packages` is `[{"name", "count"}]`: each package of the lot,
            with its active enrollments in the lot.

        Raises:
            ForbiddenError: The campaign does not exist, is outside the operating area, or
                is scheduled or cancelled. A closed campaign is shown: it may close while
                the installer reads the list.
            UnauthorizedError: No installer has this id any more.
            DatabaseConnectionError: The database cannot be read (flow 2.b1).
        """
        installer = self._installer(installer_id)
        self.municipality_controller.update_status()
        campaign = self.municipality_controller.get_campaign(campaign_id)
        if (
            campaign is None
            or campaign.municipality.region_id != installer.region_id
            or campaign.municipality.province not in _area(installer.operating_area)
        ):
            raise ForbiddenError(CAMPAIGN_OUTSIDE_AREA_MESSAGE)
        if campaign.status not in VISIBLE_STATUSES:
            raise ForbiddenError(CAMPAIGN_NOT_OPEN_MESSAGE)
        lots = self.municipality_controller.list_lots(campaign.id)
        counts = self.citizen_controller.count_lot_enrollments([lot.id for lot in lots])
        return {
            "campaign": _campaign_header(campaign),
            "lots": [_lot(lot, counts.get(lot.id, {})) for lot in lots],
        }

    def _installer(self, installer_id: int) -> Installer:
        """Return the logged-in installer, or raise `UnauthorizedError`."""
        installer = self.region_controller.get_installer(installer_id)
        if installer is None:
            raise UnauthorizedError()
        return installer


def _key(text: str) -> str:
    """Return the text as names are compared.

    Lower case, no accents, straight apostrophes and single spaces, none around it: the same
    for the filter typed and for the name saved in the database (issue #45 review).
    """
    text = " ".join(text.replace("\u2019", "'").replace("`", "'").casefold().split())
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


_MUNICIPALITIES = {_key(name): (name, code) for name, code in MUNICIPALITIES.items()}
"""The municipalities of Campania by `_key` of their name: the ISTAT name and province."""


def _territory(text: str) -> tuple[list[str], str | None]:
    """Return the province codes and the municipality that the filter names.

    A name that is both a province and a municipality ("Salerno") is the province.

    Raises:
        InvalidDataError: The filter names no territory of the region (flow 1.a2).
    """
    key = _key(text)
    if key in (_key(REGION), _key(_REGION_PREFIX + REGION)):
        return list(PROVINCES.values()), None
    province = key.removeprefix(_PROVINCE_PREFIX)
    for name, code in PROVINCES.items():
        if province == _key(name):
            return [code], None
    if key in _MUNICIPALITIES:
        name, code = _MUNICIPALITIES[key]
        return [code], name
    raise InvalidDataError(INVALID_FILTER_MESSAGE.format(_shown(text)), fields=["geo_filter"])


def _clean(value: object) -> str:
    """Return the filter with single spaces and none around it; empty when it is not text."""
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()


def _shown(text: str) -> str:
    """Return the filter as quoted in a message, cut when it is too long."""
    if len(text) <= MAX_FILTER_LENGTH:
        return text
    return text[:MAX_FILTER_LENGTH] + "…"


def _area(operating_area: str) -> list[str]:
    """Return the province codes of an operating area; none for an unknown area."""
    if operating_area == REGION:
        return list(PROVINCES.values())
    code = PROVINCES.get(operating_area)
    return [code] if code else []


def _area_label(operating_area: str) -> str:
    """Return the operating area as the warning names it."""
    if operating_area == REGION:
        return f"Regione {REGION}"
    if operating_area in PROVINCES:
        return f"Provincia di {operating_area}"
    return operating_area


def _campaign_header(campaign: Campaign) -> dict:
    """Return what the pages show of a campaign."""
    return {
        "id": campaign.id,
        "name": campaign.name,
        "municipality": campaign.municipality.name,
        "province": campaign.municipality.province,
        "closing_date": campaign.closing_date.isoformat(),
        "status": campaign.status.name,
    }


def _campaign(campaign: Campaign) -> dict:
    """Return a campaign of the list, with its number of lots."""
    return _campaign_header(campaign) | {"lot_count": len(campaign.lots)}


def _lot(lot: Lot, counts: dict[str, int]) -> dict:
    """Return a lot with its packages and their enrollments."""
    names = [package.name for package in sorted(lot.packages, key=lambda package: package.id)]
    names += sorted(name for name in counts if name not in names)
    return {
        "id": lot.id,
        "name": lot.name,
        "member_count": lot.member_count,
        "total_power_kwp": lot.total_power_kwp,
        "latitude": lot.latitude,
        "longitude": lot.longitude,
        "status": lot.status.name,
        "offers_closing_date": lot.offers_closing_date.isoformat(),
        "packages": [{"name": name, "count": counts.get(name, 0)} for name in names],
    }
