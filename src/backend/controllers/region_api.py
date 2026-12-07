"""Endpoints of the Region Management subsystem: installer and municipality credentials.

Installers: RF_GR_4, UC_GR_4 (issue #35). Municipalities: RF_GR_5 (issue #37), RF_GR_1,
RF_GR_2 and RF_GR_3 (issue #74).
"""

from collections.abc import Callable
from typing import Any

from flask import Blueprint, Response, g, jsonify, request

from controllers.auth import role_required
from errors import BrightSideError
from models.credentials import Role
from services.region.region_controller import RegionController

region_blueprint = Blueprint("region", __name__, url_prefix="/api/region")

# JSON keys (docs/conventions.md section 3.2): Python names -> camelCase.
_CAMEL_CASE = {
    "installer_id": "installerId",
    "company_name": "companyName",
    "vat_number": "vatNumber",
    "certified_email": "certifiedEmail",
    "contact_person": "contactPerson",
    "operating_area": "operatingArea",
    "municipality_id": "municipalityId",
}
_INSTALLER_FIELDS = (
    "companyName",
    "vatNumber",
    "certifiedEmail",
    "contactPerson",
    "operatingArea",
)
"""The only body keys read by `POST /installers`: the region comes from the token."""
_FROM_CAMEL_CASE = {value: key for key, value in _CAMEL_CASE.items()}


def region_controller() -> RegionController:
    """Return a `RegionController` on the database of the request."""
    return RegionController.default()


@region_blueprint.post("/installers")
@role_required(Role.REGION)
def register_installer() -> tuple[Response, int]:
    """Register an installer of the logged-in region and generate its credentials (UC_GR_4).

    Request body: `{"companyName", "vatNumber", "certifiedEmail", "contactPerson",
    "operatingArea"}`. Other keys are ignored.

    Returns:
        Status 201 with `{"installerId", "username", "password", "message"}`. The password is
        in clear text only in this response: the database keeps its salted hash.
    """
    body = _body()
    installer_data = {_FROM_CAMEL_CASE[key]: body.get(key) for key in _INSTALLER_FIELDS}
    result = _in_camel_case(
        lambda: region_controller().register_installer(installer_data, g.user["user_id"])
    )
    return jsonify(result), 201


@region_blueprint.get("/installers")
@role_required(Role.REGION)
def list_installers() -> Response:
    """Return the installers registered by the logged-in region, by company name.

    Returns:
        Status 200 with `[{"id", "companyName", "vatNumber", "certifiedEmail",
        "contactPerson", "operatingArea"}]`.
    """
    installers = region_controller().list_installers(g.user["user_id"])
    return jsonify([_camel_case_keys(installer) for installer in installers])


@region_blueprint.post("/municipalities")
@role_required(Role.REGION)
def create_municipality() -> tuple[Response, int]:
    """Register a municipality of the logged-in region and generate its credentials (RF_GR_5).

    Request body: `{"name", "province", "email"}`, the province as its two-letter code
    (e.g. "NA"). Other keys, a region among them, are ignored: the region comes from the
    token.

    Returns:
        Status 201 with `{"municipalityId", "username", "password", "message"}`. The
        password is in clear text only in this response: the database keeps its salted hash.
    """
    body = _body()
    result = _in_camel_case(
        lambda: region_controller().create_municipality(
            body.get("name"), body.get("province"), body.get("email"), g.user["user_id"]
        )
    )
    return jsonify(result), 201


@region_blueprint.get("/municipalities")
@role_required(Role.REGION)
def list_municipalities() -> Response:
    """Return the municipalities registered by the logged-in region, by name (RF_GR_5).

    Returns:
        Status 200 with `[{"id", "name", "province", "email", "active"}]`.
    """
    municipalities = region_controller().list_region_municipalities(g.user["user_id"])
    return jsonify([_camel_case_keys(municipality) for municipality in municipalities])


@region_blueprint.put("/municipalities/<int:municipality_id>")
@role_required(Role.REGION)
def update_municipality(municipality_id: int) -> Response:
    """Change the profile of a municipality of the logged-in region (RF_GR_1, RF_GU_3).

    Request body: `{"name", "province", "email"}`, as `POST /municipalities`. Other keys are
    ignored: the region comes from the token.

    Returns:
        Status 200 with `{"id", "name", "province", "email", "message"}`; the PEC, in lower
        case, is also the new username of the municipality.
    """
    body = _body()
    result = _in_camel_case(
        lambda: region_controller().update_municipality(
            g.user["user_id"],
            municipality_id,
            body.get("name"),
            body.get("province"),
            body.get("email"),
        )
    )
    return jsonify(result)


@region_blueprint.post("/municipalities/<int:municipality_id>/credentials")
@role_required(Role.REGION)
def regenerate_municipality_credentials(municipality_id: int) -> Response:
    """Give a municipality of the logged-in region a new generated password (RF_GR_2, RF_GU_2).

    No request body.

    Returns:
        Status 200 with `{"municipalityId", "username", "password", "message"}`. The password
        is in clear text only in this response: the database keeps its salted hash.
    """
    result = _in_camel_case(
        lambda: region_controller().regenerate_municipality_credentials(
            g.user["user_id"], municipality_id
        )
    )
    return jsonify(result)


@region_blueprint.post("/municipalities/<int:municipality_id>/disable")
@role_required(Role.REGION)
def disable_municipality(municipality_id: int) -> Response:
    """Disable the account of a municipality of the logged-in region (RF_GR_3).

    No request body. Its campaigns do not change; disabling it twice is not an error.

    Returns:
        Status 200 with `{"id", "active": false, "message"}`.
    """
    result = _in_camel_case(
        lambda: region_controller().disable_municipality(g.user["user_id"], municipality_id)
    )
    return jsonify(result)


@region_blueprint.post("/municipalities/<int:municipality_id>/enable")
@role_required(Role.REGION)
def enable_municipality(municipality_id: int) -> Response:
    """Enable again the account of a municipality of the logged-in region (RF_GR_3).

    No request body. Enabling it twice is not an error.

    Returns:
        Status 200 with `{"id", "active": true, "message"}`.
    """
    result = _in_camel_case(
        lambda: region_controller().enable_municipality(g.user["user_id"], municipality_id)
    )
    return jsonify(result)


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
