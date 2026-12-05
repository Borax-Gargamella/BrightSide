"""Endpoints of the Installer Management subsystem: campaigns, lots and offers.

RF_GI_1 and UC_GI_1 (campaigns and lots), RF_GI_2 and UC_GI_2 (offers, issue #47).
"""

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
    "already_submitted": "alreadySubmitted",
    "lot_id": "lotId",
    "price_per_kwp": "pricePerKwp",
    "warranty_years": "warrantyYears",
    "installation_days": "installationDays",
}

_OFFER_FIELDS = ("price_per_kwp", "warranty_years", "installation_days")
"""Fields of the offer form (UC_GI_2, step 3), read from the body in camelCase."""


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


@installer_blueprint.get("/lots/<int:lot_id>/offer")
@role_required(Role.INSTALLER)
def start_offer_submission(lot_id: int) -> Response:
    """Open the offer form of a lot of the operating area (UC_GI_2, step 2).

    Returns:
        Status 200 with `{"lot": {"id", "name", "campaign", "municipality", "memberCount",
        "totalPowerKwp", "packages", "offersClosingDate"}, "alreadySubmitted", "offer",
        "message"}`: with a submitted offer (flow 2.a1) `offer` is `{"id", "lotId",
        "pricePerKwp", "warrantyYears", "installationDays", "status"}` and `message` says
        it can be changed or withdrawn. 403 `FORBIDDEN` for a lot that does not exist or is
        outside the operating area; 409 `CONFLICT` for a closed lot (flow 2.b1).
    """
    result = _in_camel_case(
        lambda: installer_controller().start_offer_submission(g.user["user_id"], lot_id)
    )
    return jsonify(result)


@installer_blueprint.post("/lots/<int:lot_id>/offer")
@role_required(Role.INSTALLER)
def submit_offer(lot_id: int) -> tuple[Response, int]:
    """Submit the offer of the installer for a lot (UC_GI_2, steps 4-7).

    Body: `{"pricePerKwp", "warrantyYears", "installationDays"}`.

    Returns:
        Status 201 with `{"offer", "message"}`; 400 `INVALID_DATA` with every wrong field in
        `fields` (flow 4.a1); 409 `CONFLICT` when the deadline has passed (2.b1, 4.b1) or
        the offer was already submitted (2.a1); 500 `PERSISTENCE_ERROR` (7.a1).
    """
    offer_data = _offer_body()
    result = _in_camel_case(
        lambda: installer_controller().submit_offer(g.user["user_id"], lot_id, offer_data)
    )
    return jsonify(result), 201


@installer_blueprint.put("/lots/<int:lot_id>/offer")
@role_required(Role.INSTALLER)
def update_offer(lot_id: int) -> Response:
    """Change the submitted offer of the installer, before the deadline (RF_GI_2).

    Body: as `submit_offer`.

    Returns:
        Status 200 with `{"offer", "message"}`; 400, 403, 409 and 500 as `submit_offer`.
    """
    offer_data = _offer_body()
    result = _in_camel_case(
        lambda: installer_controller().update_offer(g.user["user_id"], lot_id, offer_data)
    )
    return jsonify(result)


@installer_blueprint.delete("/lots/<int:lot_id>/offer")
@role_required(Role.INSTALLER)
def withdraw_offer(lot_id: int) -> Response:
    """Withdraw the submitted offer of the installer, before the deadline (RF_GI_2).

    Returns:
        Status 200 with `{"offer", "message"}`, the offer with status `WITHDRAWN`; 403 and
        409 as `submit_offer`.
    """
    result = _in_camel_case(
        lambda: installer_controller().withdraw_offer(g.user["user_id"], lot_id)
    )
    return jsonify(result)


def _offer_body() -> dict:
    """Return the fields of the offer form from the JSON body, with Python names."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        body = {}
    return {field: body.get(_CAMEL_CASE[field]) for field in _OFFER_FIELDS}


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
