"""Endpoints of the Municipality Management subsystem.

Campaign creation (RF_GCO_1, UC_GCO_1), the campaigns of the municipality and their
enrollments (RF_GCO_4).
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
}
_FROM_CAMEL_CASE = {"name": "name"} | {value: key for key, value in _CAMEL_CASE.items()}
_CAMPAIGN_FIELDS = ("name", "openingDate", "closingDate", "minEnrollments", "packageIds")
"""The only body keys read by `POST /campaigns`: the municipality comes from the token."""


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


def _body() -> dict:
    """Return the JSON object of the request, or an empty one."""
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _camel_case_keys(values: dict) -> dict:
    """Return the dictionary with its keys in camelCase."""
    return {_CAMEL_CASE.get(key, key): value for key, value in values.items()}


def _in_camel_case(call: Callable[[], dict]) -> Any:
    """Run the call and give its result and the `fields` of its errors in camelCase."""
    try:
        result = call()
    except BrightSideError as error:
        error.fields = [_CAMEL_CASE.get(field, field) for field in error.fields]
        raise
    return _camel_case_keys(result)
