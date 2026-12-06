"""Endpoints of the Citizen Management subsystem.

Registration and ISEE band (RF_GCI_12, RF_GCI_3), profile and credentials (RF_GCI_13,
RF_GCI_11), properties (RF_GCI_1), yearly consumption (RF_GCI_2), size of the photovoltaic
system (RF_GCI_7), energy sheet generation (UC_GCI_15), campaigns of the citizen's
municipalities (RF_GCI_4) and the enrollments in them (RF_GCI_5).
"""

from collections.abc import Callable
from typing import Any

from flask import Blueprint, Response, g, jsonify, request

from controllers.auth import role_required
from dao.citizen_dao import CitizenDAO
from dao.user_dao import UserDAO
from errors import BrightSideError, InvalidDataError
from models.credentials import Role
from services.citizen.citizen_controller import CitizenController
from services.citizen.energy_sheet_generation_service import EnergySheetGenerationService
from services.region.region_controller import RegionController
from services.user.user_controller import UserController

citizen_blueprint = Blueprint("citizen", __name__, url_prefix="/api/citizen")

# JSON keys (docs/conventions.md section 3.2): Python names -> camelCase.
_CAMEL_CASE = {
    "citizen_id": "citizenId",
    "first_name": "firstName",
    "last_name": "lastName",
    "isee_band": "iseeBand",
    "municipality_id": "municipalityId",
    "roof_type": "roofType",
    "roof_orientation": "roofOrientation",
    "available_area": "availableArea",
    "contracted_power": "contractedPower",
    "annual_consumption": "annualConsumption",
    "opening_date": "openingDate",
    "closing_date": "closingDate",
    "min_enrollments": "minEnrollments",
    "enrollment_count": "enrollmentCount",
    "enrollment_id": "enrollmentId",
    "enrollment_date": "enrollmentDate",
    "campaign_id": "campaignId",
    "package_id": "packageId",
    "energy_sheet_id": "energySheetId",
    "generation_date": "generationDate",
    "system_size": "systemSize",
    "rec_zone": "recZone",
    "battery_benefit": "batteryBenefit",
    "property_data": "propertyData",
    "property_id": "propertyId",
    "annual_yield": "annualYield",
    "estimated_production": "estimatedProduction",
    "limited_by": "limitedBy",
    "current_password": "currentPassword",
    "new_password": "newPassword",
    "new_email": "newEmail",
}

_PROPERTY_FIELDS = (
    "address",
    "municipality_id",
    "roof_type",
    "roof_orientation",
    "available_area",
    "contracted_power",
)
"""Data of a property that the citizen sends; the yearly consumption has its own endpoint."""


def citizen_controller() -> CitizenController:
    """Return a `CitizenController` on the database of the request."""
    return CitizenController(CitizenDAO(), UserController(UserDAO()))


def energy_sheet_service() -> EnergySheetGenerationService:
    """Return an `EnergySheetGenerationService` for the citizen of the token (UC_GCI_15)."""
    return EnergySheetGenerationService(CitizenDAO(), g.user["user_id"])


@citizen_blueprint.get("/campaigns")
@role_required(Role.CITIZEN)
def list_campaigns() -> Response:
    """Return the open campaigns of the municipalities of the citizen's properties (RF_GCI_4).

    Returns:
        Status 200 with `[{"id", "name", "municipalityId", "municipality", "province",
        "openingDate", "closingDate", "minEnrollments", "enrollmentCount", "status",
        "packages"}]`;
        `packages` is `[{"id", "name", "description"}]`.
    """
    campaigns = _in_camel_case(lambda: citizen_controller().list_campaigns(g.user["user_id"]))
    return jsonify(campaigns)


@citizen_blueprint.get("/campaigns/<int:campaign_id>")
@role_required(Role.CITIZEN)
def get_campaign(campaign_id: int) -> Response:
    """Return a campaign of the citizen's municipalities (RF_GCI_4).

    Returns:
        Status 200 with the campaign, as in the list; 403 `FORBIDDEN` for a campaign that
        does not exist, of another municipality, scheduled or cancelled.
    """
    campaign = _in_camel_case(
        lambda: citizen_controller().get_campaign(g.user["user_id"], campaign_id)
    )
    return jsonify(campaign)


@citizen_blueprint.post("/enrollments")
@role_required(Role.CITIZEN)
def join_campaign() -> tuple[Response, int]:
    """Enroll the citizen in an open campaign (RF_GCI_5).

    Request body: `{"campaignId", "packageId", "energySheetId"}`, positive integers. Other
    keys are ignored: the citizen is the one of the token.

    Returns:
        Status 201 with `{"enrollmentId", "enrollmentCount", "message"}`; 400 `INVALID_DATA`
        with `fields`, 403 `FORBIDDEN` for a campaign outside the citizen's municipalities,
        409 `CONFLICT` for a campaign that is not open or an energy sheet already used.
    """
    body = _body()
    result = _in_camel_case(
        lambda: citizen_controller().join_campaign(
            g.user["user_id"],
            body.get("campaignId"),
            body.get("packageId"),
            body.get("energySheetId"),
        )
    )
    return jsonify(result), 201


@citizen_blueprint.get("/enrollments")
@role_required(Role.CITIZEN)
def list_enrollments() -> Response:
    """Return the enrollments of the citizen, the latest first (RF_GCI_5).

    Returns:
        Status 200 with `[{"id", "enrollmentDate", "status", "campaignId", "campaign",
        "packageId", "package", "energySheetId"}]`.
    """
    enrollments = _in_camel_case(lambda: citizen_controller().list_enrollments(g.user["user_id"]))
    return jsonify(enrollments)


@citizen_blueprint.get("/energy-sheets")
@role_required(Role.CITIZEN)
def list_energy_sheets() -> Response:
    """Return the energy sheets of the citizen, the latest first (RF_GCI_5).

    Returns:
        Status 200 with `[{"id", "generationDate", "systemSize", "recZone", "propertyId",
        "address", "annualConsumption", "municipalityId", "municipality", "province"}]`.
    """
    sheets = _in_camel_case(lambda: citizen_controller().list_energy_sheets(g.user["user_id"]))
    return jsonify(sheets)


@citizen_blueprint.post("/registration")
def register() -> tuple[Response, int]:
    """Register a citizen; no token needed (RF_GCI_12).

    Request body: `{"firstName", "lastName", "email", "password", "iseeBand"}`; `iseeBand`
    is the name of an `IseeBand`, or null or missing when the citizen prefers not to say.

    Returns:
        Status 201 with `{"citizenId"}`.
    """
    body = _body()
    result = _in_camel_case(
        lambda: citizen_controller().register(
            body.get("firstName"),
            body.get("lastName"),
            body.get("email"),
            body.get("password"),
            body.get("iseeBand"),
        )
    )
    return jsonify(result), 201


@citizen_blueprint.put("/profile/isee-band")
@role_required(Role.CITIZEN)
def update_isee_band() -> Response:
    """Change the ISEE band of the logged-in citizen (RF_GCI_3).

    Request body: `{"iseeBand"}`, the name of an `IseeBand` or null. The key is required,
    so that an empty or non-JSON body never clears the band by mistake.

    Returns:
        Status 200 with `{"iseeBand"}`.

    Raises:
        InvalidDataError: The body has no `iseeBand` key (`fields == ["iseeBand"]`).
    """
    body = _body()
    if "iseeBand" not in body:
        raise InvalidDataError(fields=["iseeBand"])
    result = _in_camel_case(
        lambda: citizen_controller().update_isee_band(g.user["user_id"], body.get("iseeBand"))
    )
    return jsonify(result)


@citizen_blueprint.get("/profile")
@role_required(Role.CITIZEN)
def get_profile() -> Response:
    """Return the profile of the logged-in citizen (RF_GCI_13, issue #49).

    Returns:
        Status 200 with `{"firstName", "lastName", "email", "iseeBand"}`; `iseeBand` is the
        name of an `IseeBand` or null.
    """
    result = _in_camel_case(lambda: citizen_controller().get_profile(g.user["user_id"]))
    return jsonify(result)


@citizen_blueprint.put("/profile")
@role_required(Role.CITIZEN)
def update_profile() -> Response:
    """Change the first and last name of the logged-in citizen (RF_GCI_13, issue #49).

    Request body: `{"firstName", "lastName"}`, both required. Other keys are ignored: the
    e-mail and the password change with `PUT /credentials`, the ISEE band with
    `PUT /profile/isee-band`.

    Returns:
        Status 200 with the profile, as `GET /profile`, and `"message"`. 400 `INVALID_DATA`
        with `fields`.
    """
    body = _body()
    result = _in_camel_case(
        lambda: citizen_controller().update_profile(
            g.user["user_id"], body.get("firstName"), body.get("lastName")
        )
    )
    return jsonify(result)


@citizen_blueprint.put("/credentials")
@role_required(Role.CITIZEN)
def update_credentials() -> Response:
    """Change the e-mail, the password or both of the logged-in citizen (RF_GCI_11, #49).

    Request body: `{"currentPassword", "newPassword", "newEmail"}`; `currentPassword` is
    required, a new value that does not change is null or missing. The new e-mail is also
    the new username. The token of the request stays valid.

    Returns:
        Status 200 with `{"email", "message"}`. 400 `INVALID_DATA` on `currentPassword`
        (also when it is wrong), `newPassword` or `newEmail`; 409 `CONFLICT` "Indirizzo
        e-mail già registrato" on `newEmail`; 500 `DATA_PERSISTENCE_ERROR`.
    """
    body = _body()
    result = _in_camel_case(
        lambda: citizen_controller().update_credentials(
            g.user["user_id"],
            body.get("currentPassword"),
            body.get("newPassword"),
            body.get("newEmail"),
        )
    )
    return jsonify(result)


@citizen_blueprint.get("/properties")
@role_required(Role.CITIZEN)
def list_properties() -> Response:
    """Return the properties of the logged-in citizen (RF_GCI_1).

    Returns:
        Status 200 with an array of `{"id", "address", "municipalityId", "roofType",
        "roofOrientation", "availableArea", "contractedPower", "annualConsumption", "latitude",
        "longitude"}`;
        data not filled in are null.
    """
    result = _in_camel_case(lambda: citizen_controller().list_properties(g.user["user_id"]))
    return jsonify(result)


@citizen_blueprint.post("/properties")
@role_required(Role.CITIZEN)
def add_property() -> tuple[Response, int]:
    """Add a property of the logged-in citizen, geocoding its address (RF_GCI_1).

    Request body: `{"address", "municipalityId", "roofType", "roofOrientation",
    "availableArea", "contractedPower"}`; only `address` and `municipalityId` are required.

    Returns:
        Status 201 with the saved property, as one item of `GET /properties`. 400 with the
        invalid `fields` (also "Indirizzo non trovato" on `address`), 503 when the map
        service does not answer.
    """
    data = _property_body()
    result = _in_camel_case(lambda: citizen_controller().add_property(g.user["user_id"], data))
    return jsonify(result), 201


@citizen_blueprint.put("/properties/<int:property_id>")
@role_required(Role.CITIZEN)
def update_property(property_id: int) -> Response:
    """Change a property of the logged-in citizen (RF_GCI_1).

    Request body: as `POST /properties`; the data replace the saved ones, and a key that is
    missing clears that datum. The yearly consumption is not changed.

    Returns:
        Status 200 with the saved property. 400 and 503 as `POST /properties`, 403 for a
        property of another citizen, 404 for an unknown id.
    """
    data = _property_body()
    result = _in_camel_case(
        lambda: citizen_controller().update_property(g.user["user_id"], property_id, data)
    )
    return jsonify(result)


@citizen_blueprint.put("/properties/<int:property_id>/consumption")
@role_required(Role.CITIZEN)
def update_consumption(property_id: int) -> Response:
    """Save the yearly consumption of a property of the logged-in citizen (RF_GCI_2).

    Request body: `{"annualConsumption"}`, kWh per year, greater than 0 and at most 100,000.

    Returns:
        Status 200 with the property, as in `GET /api/citizen/properties`. 400 on
        `annualConsumption`, 403 for a property of another citizen, 404 for an unknown id.
    """
    value = _body().get("annualConsumption")
    result = _in_camel_case(
        lambda: citizen_controller().update_consumption(g.user["user_id"], property_id, value)
    )
    return jsonify(result)


@citizen_blueprint.get("/properties/<int:property_id>/plant")
@role_required(Role.CITIZEN)
def calculate_plant(property_id: int) -> Response:
    """Return the suggested photovoltaic system of a property (RF_GCI_7).

    Returns:
        Status 200 with `{"systemSize", "annualYield", "estimatedProduction", "limitedBy",
        "note"}`. 400 with the missing data in `fields`, 403 for a property of another
        citizen, 404 for an unknown id, 503 when PVGIS does not answer.
    """
    result = _in_camel_case(
        lambda: citizen_controller().calculate_plant(g.user["user_id"], property_id)
    )
    return jsonify(result)


@citizen_blueprint.get("/properties/<int:property_id>/energy-sheet/summary")
@role_required(Role.CITIZEN)
def start_sheet_generation(property_id: int) -> Response:
    """Return the summary of the data of a property before its energy sheet (UC_GCI_15).

    Returns:
        Status 200 with `{"propertyData": {"id", "address", "roofType", "roofOrientation",
        "availableArea", "contractedPower", "annualConsumption"}}`. 400 `INVALID_DATA` with
        the missing data in `fields` (flow 2.a1), 403 for a property of another citizen,
        404 for an unknown id.
    """
    result = _in_camel_case(lambda: energy_sheet_service().start_sheet_generation(property_id))
    return jsonify(result)


@citizen_blueprint.post("/properties/<int:property_id>/energy-sheet")
@role_required(Role.CITIZEN)
def generate_energy_sheet(property_id: int) -> tuple[Response, int]:
    """Generate and save the energy sheet of a property of the citizen (UC_GCI_15, step 4).

    The body is ignored: the data are read again from the database.

    Returns:
        Status 201 with `{"energySheetId", "message": "Scheda energetica salvata con
        successo"}`. 400 `INVALID_DATA` with the missing data in `fields`, 403 for a property
        of another citizen, 404 for an unknown id, 500 `DATA_PERSISTENCE_ERROR` "Errore di
        sistema, riprovare più tardi" (flow 4.b1), 503 when PVGIS does not answer.
    """
    result = _in_camel_case(
        lambda: energy_sheet_service().generate_energy_sheet({"id": property_id})
    )
    return jsonify(result), 201


@citizen_blueprint.get("/energy-sheets/<int:energy_sheet_id>")
@role_required(Role.CITIZEN)
def get_energy_sheet(energy_sheet_id: int) -> Response:
    """Return an energy sheet of the citizen (UC_GCI_15, issue #48).

    Returns:
        Status 200 with `{"id", "generationDate", "systemSize", "batteryBenefit",
        "incentives", "recZone", "propertyId", "address"}`; the empty data are null. 403 for
        a sheet of another citizen, 404 for an unknown id.
    """
    result = _in_camel_case(lambda: energy_sheet_service().get_energy_sheet(energy_sheet_id))
    return jsonify(result)


@citizen_blueprint.delete("/properties/<int:property_id>")
@role_required(Role.CITIZEN)
def remove_property(property_id: int) -> tuple[str, int]:
    """Delete a property of the logged-in citizen (RF_GCI_1).

    Returns:
        Status 204 with no body. 403 for a property of another citizen, 404 for an unknown
        id, 500 when the database refuses the delete (energy sheets of the property).
    """
    citizen_controller().remove_property(g.user["user_id"], property_id)
    return "", 204


@citizen_blueprint.get("/municipalities")
@role_required(Role.CITIZEN)
def list_municipalities() -> Response:
    """Return the municipalities a citizen can choose for a property (issue #15).

    Returns:
        Status 200 with `[{"id", "name", "province"}]`, by name.
    """
    return jsonify(RegionController.default().list_municipalities())


def _property_body() -> dict:
    """Return the property data of the request body, with the keys of the controller."""
    body = _body()
    return {field: body.get(_CAMEL_CASE.get(field, field)) for field in _PROPERTY_FIELDS}


def _body() -> dict:
    """Return the JSON object of the request, or an empty one."""
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _in_camel_case(call: Callable[[], Any]) -> Any:
    """Run the call and give its result and the `fields` of its errors in camelCase."""
    try:
        result = call()
    except BrightSideError as error:
        error.fields = [_CAMEL_CASE.get(field, field) for field in error.fields]
        raise
    return _camel(result)


def _camel(value: Any) -> Any:
    """Rename the keys of the dictionaries, also inside lists and nested dictionaries."""
    if isinstance(value, dict):
        return {_CAMEL_CASE.get(key, key): _camel(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_camel(item) for item in value]
    return value
