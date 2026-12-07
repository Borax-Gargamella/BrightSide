"""Endpoints of the Municipality Management subsystem.

Campaign creation (RF_GCO_1, UC_GCO_1), editing (RF_GCO_2) and cancellation (RF_GCO_3), the
campaigns of the municipality and their enrollments (RF_GCO_4), and the lots formed from them
(RF_GCO_6).
"""

from collections.abc import Callable
from typing import Any

from flask import Blueprint, Response, g, jsonify, request

from controllers.auth import role_required
from errors import BrightSideError
from models.credentials import Role
from services.municipality.municipality_controller import MunicipalityController

municipality_blueprint = Blueprint("municipality", __name__, url_prefix="/api/municipality")

# JSON keys (docs/conventions.md section 3.2): Python names -> camelCase.
_CAMEL_CASE = {
    "campaign_id": "campaignId",
    "opening_date": "openingDate",
    "closing_date": "closingDate",
    "min_enrollments": "minEnrollments",
    "package_ids": "packageIds",
    "enrollment_date": "enrollmentDate",
    "isee_band": "iseeBand",
    "member_count": "memberCount",
    "total_power_kwp": "totalPowerKwp",
    "offers_closing_date": "offersClosingDate",
    "has_offers": "hasOffers",
    "enrollment_ids": "enrollmentIds",
    "package_id": "packageId",
    "lot_id": "lotId",
    "system_size": "systemSize",
    "without_location": "withoutLocation",
    "by_status": "byStatus",
    "by_package": "byPackage",
    "low_isee_share": "lowIseeShare",
    "active_enrollments": "activeEnrollments",
    "threshold_reached": "thresholdReached",
}
_FROM_CAMEL_CASE = {"name": "name"} | {value: key for key, value in _CAMEL_CASE.items()}
_CAMPAIGN_FIELDS = ("name", "openingDate", "closingDate", "minEnrollments", "packageIds")
"""The only body keys read by `POST /campaigns` and `PUT /campaigns/<id>`: the municipality
comes from the token."""


def municipality_controller() -> MunicipalityController:
    """Return a `MunicipalityController` on the database of the request."""
    return MunicipalityController.default()


@municipality_blueprint.get("/packages")
@role_required(Role.MUNICIPALITY)
def get_available_packages() -> Response:
    """Return the packages of the creation form (SD_GCO_1, step 2).

    Returns:
        Status 200 with `[{"id", "name", "description"}]`, ordered by id.
    """
    return jsonify(municipality_controller().get_available_packages())


@municipality_blueprint.post("/campaigns")
@role_required(Role.MUNICIPALITY)
def create_campaign() -> tuple[Response, int]:
    """Create a campaign of the logged-in municipality (UC_GCO_1).

    Request body: `{"name", "openingDate", "closingDate", "minEnrollments", "packageIds"}`,
    dates `YYYY-MM-DD`, `packageIds` the ids of `GET /packages`. Other keys are ignored.

    Returns:
        Status 201 with `{"campaignId", "status", "message"}`.
    """
    body = _body()
    campaign_data = {_FROM_CAMEL_CASE[key]: body.get(key) for key in _CAMPAIGN_FIELDS}
    result = _in_camel_case(
        lambda: municipality_controller().create_campaign(campaign_data, g.user["user_id"])
    )
    return jsonify(result), 201


@municipality_blueprint.put("/campaigns/<int:campaign_id>")
@role_required(Role.MUNICIPALITY)
def update_campaign(campaign_id: int) -> Response:
    """Change a campaign of the logged-in municipality according to its status (RF_GCO_2).

    Request body: as `POST /campaigns`. A scheduled campaign changes every field, an open
    one only `closingDate`. Other keys are ignored.

    Returns:
        Status 200 with the campaign as one item of `GET /campaigns` and `"message"`. 400
        for invalid fields or dates, 403 for a campaign that does not exist or belongs to
        another municipality, 409 for a cancelled or closed campaign.
    """
    body = _body()
    campaign_data = {_FROM_CAMEL_CASE[key]: body.get(key) for key in _CAMPAIGN_FIELDS}
    result = _in_camel_case(
        lambda: municipality_controller().update_campaign(
            g.user["user_id"], campaign_id, campaign_data
        )
    )
    return jsonify(result)


@municipality_blueprint.post("/campaigns/<int:campaign_id>/cancellation")
@role_required(Role.MUNICIPALITY)
def cancel_campaign(campaign_id: int) -> Response:
    """Cancel a scheduled or open campaign of the logged-in municipality (RF_GCO_3).

    No request body is read. The lots, enrollments and offers of the campaign do not change.

    Returns:
        Status 200 with `{"campaignId", "status", "notification", "message"}`; `status` is
        `"CANCELLED"`, `notification` is `"SENT"`, `"NOT_SENT"` or `"NO_MEMBERS"`. 403 for a
        campaign that does not exist or belongs to another municipality, 409 for a cancelled
        or closed campaign.
    """
    result = municipality_controller().cancel_campaign(g.user["user_id"], campaign_id)
    return jsonify(_camel_case_keys(result))


@municipality_blueprint.get("/campaigns")
@role_required(Role.MUNICIPALITY)
def list_campaigns() -> Response:
    """Return the campaigns of the logged-in municipality, latest opening date first.

    Returns:
        Status 200 with `[{"id", "name", "openingDate", "closingDate", "minEnrollments",
        "status", "packages"}]`; `packages` holds the names of the admitted packages.
    """
    campaigns = municipality_controller().list_campaigns(g.user["user_id"])
    return jsonify([_camel_case_keys(campaign) for campaign in campaigns])


@municipality_blueprint.get("/campaigns/<int:campaign_id>/enrollments")
@role_required(Role.MUNICIPALITY)
def list_enrollments(campaign_id: int) -> Response:
    """Return every enrollment of a campaign of the logged-in municipality (RF_GCO_4).

    No request body. Enrollments of any status, the latest first; no names or e-mails of
    the citizens.

    Returns:
        Status 200 with `[{"enrollmentDate", "status", "package", "address", "iseeBand"}]`;
        `address` is "" without an energy sheet, `iseeBand` null when not given. Status 403
        for a campaign that does not exist or belongs to another municipality.
    """
    enrollments = municipality_controller().list_enrollments(g.user["user_id"], campaign_id)
    return jsonify([_camel_case_keys(enrollment) for enrollment in enrollments])


@municipality_blueprint.get("/campaigns/<int:campaign_id>/map")
@role_required(Role.MUNICIPALITY)
def get_enrollment_map(campaign_id: int) -> Response:
    """Return the map points of the enrollments of a campaign of the municipality (RF_GCO_4).

    No request body. Enrollments of any status, the latest first; only the coordinates saved
    in the database, the map service is not called; no names, e-mails or addresses.

    Returns:
        Status 200 with `{"points": [{"latitude", "longitude", "package", "status"}],
        "withoutLocation"}`; `withoutLocation` counts the enrollments without coordinates
        or without an energy sheet. Status 403 for a campaign that does not exist or
        belongs to another municipality.
    """
    result = _in_camel_case(
        lambda: municipality_controller().get_enrollment_map(g.user["user_id"], campaign_id)
    )
    return jsonify(result)


@municipality_blueprint.get("/campaigns/<int:campaign_id>/statistics")
@role_required(Role.MUNICIPALITY)
def enrollment_statistics(campaign_id: int) -> Response:
    """Return the enrollments of a campaign of the municipality counted (RF_GCO_4).

    No request body. Only the top-level keys are in camelCase: the inner keys are data
    (status names and package names) and are kept as they are.

    Returns:
        Status 200 with `{"byStatus": {status: count}, "byPackage": {package: count},
        "lowIseeShare", "activeEnrollments", "minEnrollments", "thresholdReached"}`;
        `byStatus` counts the enrollments of any status, with every status; `byPackage`
        counts only the active enrollments, with every package admitted by the campaign.
        `lowIseeShare` is the share (0 to 1, two decimals) of the active enrollments whose
        citizen is in the low ISEE band, 0 without active enrollments; `activeEnrollments`
        and `minEnrollments` are integers, and `thresholdReached` tells whether the active
        enrollments are at least `minEnrollments` (issue #42). Status 403 for a campaign that
        does not exist or belongs to another municipality.
    """
    statistics = municipality_controller().enrollment_statistics(g.user["user_id"], campaign_id)
    return jsonify(_camel_case_keys(statistics))


@municipality_blueprint.get("/campaigns/<int:campaign_id>/lots")
@role_required(Role.MUNICIPALITY)
def list_campaign_lots(campaign_id: int) -> Response:
    """Return the lots of a campaign of the logged-in municipality and its enrollments (RF_GCO_6).

    Returns:
        Status 200 with `{"campaign": {"id", "name", "status", "closingDate"}, "lots": [lot],
        "enrollments": [{"id", "enrollmentDate", "packageId", "package", "address", "lotId",
        "latitude", "longitude", "systemSize"}]}`; a lot is `{"id", "name", "memberCount",
        "totalPowerKwp", "latitude", "longitude", "status", "offersClosingDate",
        "packages": [{"id", "name"}], "hasOffers", "enrollmentIds"}`. Only the active
        enrollments, without names or e-mails. Status 403 for a campaign that does not
        exist or belongs to another municipality.
    """
    result = _in_camel_case(
        lambda: municipality_controller().list_campaign_lots(g.user["user_id"], campaign_id)
    )
    return jsonify(result)


@municipality_blueprint.post("/campaigns/<int:campaign_id>/lots")
@role_required(Role.MUNICIPALITY)
def create_lot(campaign_id: int) -> tuple[Response, int]:
    """Form a lot of a campaign of the logged-in municipality (RF_GCO_6).

    Request body: `{"name", "enrollmentIds", "offersClosingDate"}`, the date `YYYY-MM-DD`.
    Other keys are ignored.

    Returns:
        Status 201 with the lot, as in `GET /campaigns/<id>/lots`, and `"message"`.
        400 for invalid fields or enrollments, 403 as `GET`, 409 for a cancelled campaign or
        an enrollment already in a lot.
    """
    body = _body()
    result = _in_camel_case(
        lambda: municipality_controller().create_lot(
            g.user["user_id"],
            campaign_id,
            body.get("name"),
            body.get("enrollmentIds"),
            body.get("offersClosingDate"),
        )
    )
    return jsonify(result), 201


@municipality_blueprint.put("/lots/<int:lot_id>")
@role_required(Role.MUNICIPALITY)
def update_lot(lot_id: int) -> Response:
    """Change the enrollments and the offers deadline of a lot (RF_GCO_6).

    Request body: `{"enrollmentIds", "offersClosingDate"}`; the name does not change. Other
    keys are ignored.

    Returns:
        Status 200 with the lot computed again and `"message"`. 400 as `POST`, 403 for a lot
        that does not exist or is of another municipality, 409 for a closed lot, a lot with
        offers or an enrollment in another lot.
    """
    body = _body()
    result = _in_camel_case(
        lambda: municipality_controller().update_lot(
            g.user["user_id"], lot_id, body.get("enrollmentIds"), body.get("offersClosingDate")
        )
    )
    return jsonify(result)


@municipality_blueprint.delete("/lots/<int:lot_id>")
@role_required(Role.MUNICIPALITY)
def delete_lot(lot_id: int) -> tuple[str, int]:
    """Delete a lot; its enrollments are in no lot again (RF_GCO_6).

    Returns:
        Status 204 with no body. 403 and 409 as `PUT`.
    """
    municipality_controller().delete_lot(g.user["user_id"], lot_id)
    return "", 204


def _body() -> dict:
    """Return the JSON object of the request, or an empty one."""
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _camel_case_keys(values: dict) -> dict:
    """Return the dictionary with its keys in camelCase."""
    return {_CAMEL_CASE.get(key, key): value for key, value in values.items()}


def _camel(value: Any) -> Any:
    """Return the value with the keys of every dictionary in it in camelCase."""
    if isinstance(value, dict):
        return {_CAMEL_CASE.get(key, key): _camel(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_camel(item) for item in value]
    return value


def _in_camel_case(call: Callable[[], dict]) -> Any:
    """Run the call and give its result and the `fields` of its errors in camelCase."""
    try:
        result = call()
    except BrightSideError as error:
        error.fields = [_CAMEL_CASE.get(field, field) for field in error.fields]
        raise
    return _camel(result)
