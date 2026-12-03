"""Endpoints of the Installer Management subsystem: campaigns and lots (RF_GI_1, UC_GI_1)."""

from collections.abc import Callable
from typing import Any

from flask import Blueprint, Response, g, jsonify, request

from controllers.auth import role_required
from errors import BrightSideError
from models.credentials import Role
from services.installer.installer_controller import InstallerController

installer_blueprint = Blueprint("installer", __name__, url_prefix="/api/installer")

# JSON keys (docs/conventions.md section 3.2): Python names -> camelCase.
_CAMEL_CASE = {
    "company_name": "companyName",
    "operating_area": "operatingArea",
    "geo_filter": "geoFilter",
    "closing_date": "closingDate",
    "lot_count": "lotCount",
    "member_count": "memberCount",
    "total_power_kwp": "totalPowerKwp",
    "offers_closing_date": "offersClosingDate",
}


def installer_controller() -> InstallerController:
    """Return an `InstallerController` on the database of the request."""
    return InstallerController.default()


@installer_blueprint.get("/profile")
@role_required(Role.INSTALLER)
def get_operating_area() -> Response:
    """Return the company name and the operating area of the installer (issue #45).

    Returns:
        Status 200 with `{"companyName", "operatingArea"}`.
    """
    profile = _in_camel_case(lambda: installer_controller().get_operating_area(g.user["user_id"]))
    return jsonify(profile)


@installer_blueprint.get("/campaigns")
@role_required(Role.INSTALLER)
def search_campaigns() -> Response:
    """Return the open campaigns of the installer's operating area (UC_GI_1, steps 1-2).

    Query parameter `geoFilter`: a province, the region or a municipality; missing or
    empty for the whole operating area.

    Returns:
        Status 200 with `[{"id", "name", "municipality", "province", "closingDate",
        "status", "lotCount"}]`; 400 `INVALID_DATA` on `geoFilter` (flow 1.a2).
    """
    geo_filter = request.args.get("geoFilter")
    campaigns = _in_camel_case(
        lambda: installer_controller().search_campaigns(g.user["user_id"], geo_filter)
    )
    return jsonify(campaigns)


@installer_blueprint.get("/campaigns/<int:campaign_id>/lots")
@role_required(Role.INSTALLER)
def get_campaign_lots(campaign_id: int) -> Response:
    """Return a campaign of the operating area with its lots (UC_GI_1, steps 3-4).

    Returns:
        Status 200 with `{"campaign": {"id", "name", "municipality", "province",
        "closingDate", "status"}, "lots": [{"id", "name", "memberCount", "totalPowerKwp",
        "latitude", "longitude", "status", "offersClosingDate", "packages": [{"name",
        "count"}]}]}`; 403 `FORBIDDEN` for a campaign outside the operating area.
    """
    result = _in_camel_case(
        lambda: installer_controller().get_campaign_lots(g.user["user_id"], campaign_id)
    )
    return jsonify(result)


def _camel_case(value: Any) -> Any:
    """Return the value with the keys of every dictionary in it in camelCase."""
    if isinstance(value, dict):
        return {_CAMEL_CASE.get(key, key): _camel_case(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_camel_case(item) for item in value]
    return value


def _in_camel_case(call: Callable[[], Any]) -> Any:
    """Run the call and give its result and the `fields` of its errors in camelCase."""
    try:
        result = call()
    except BrightSideError as error:
        error.fields = [_CAMEL_CASE.get(field, field) for field in error.fields]
        raise
    return _camel_case(result)
