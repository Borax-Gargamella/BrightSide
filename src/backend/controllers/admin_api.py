"""Endpoints of the Admin Management subsystem: the accounts of the regions (RF_GA_1)."""

from collections.abc import Callable
from typing import Any

from flask import Blueprint, Response, jsonify, request

from controllers.auth import role_required
from errors import BrightSideError
from models.credentials import Role
from services.admin.admin_controller import AdminController

admin_blueprint = Blueprint("admin", __name__, url_prefix="/api/admin")

# JSON keys (docs/conventions.md section 3.2): Python names -> camelCase.
_CAMEL_CASE = {"region_id": "regionId"}


def admin_controller() -> AdminController:
    """Return an `AdminController` on the database of the request."""
    return AdminController.default()


@admin_blueprint.post("/regions")
@role_required(Role.ADMIN)
def create_region() -> tuple[Response, int]:
    """Register a region and generate its credentials (RF_GA_1).

    Request body: `{"name", "email"}`. Other keys are ignored.

    Returns:
        Status 201 with `{"regionId", "username", "password", "message"}`. The password is in
        clear text only in this response: the database keeps its salted hash.
    """
    body = _body()
    result = _in_camel_case(
        lambda: admin_controller().create_region(body.get("name"), body.get("email"))
    )
    return jsonify(result), 201


@admin_blueprint.get("/regions")
@role_required(Role.ADMIN)
def list_regions() -> Response:
    """Return every region, by name.

    Returns:
        Status 200 with `[{"id", "name", "email"}]`.
    """
    return jsonify(admin_controller().list_regions())


def _body() -> dict:
    """Return the JSON object of the request, or an empty one."""
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _in_camel_case(call: Callable[[], dict]) -> Any:
    """Run the call and give its result and the `fields` of its errors in camelCase."""
    try:
        result = call()
    except BrightSideError as error:
        error.fields = [_CAMEL_CASE.get(field, field) for field in error.fields]
        raise
    return {_CAMEL_CASE.get(key, key): value for key, value in result.items()}
