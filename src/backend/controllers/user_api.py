"""Endpoints of the User Management subsystem: login, logout, current user (RF_GU_1, RF_GU_4)."""

from flask import Blueprint, Response, g, jsonify, request

from controllers.auth import authentication_service, login_required
from errors import InvalidDataError

user_blueprint = Blueprint("user", __name__, url_prefix="/api/user")


@user_blueprint.post("/login")
def login() -> Response:
    """Log in with username and password.

    Request body: `{"username": str, "password": str}`.

    Returns:
        Status 200 with `{"token", "role", "userId"}`; `userId` is null for the admin.
    """
    body = request.get_json(silent=True)
    body = body if isinstance(body, dict) else {}
    username = body.get("username")
    password = body.get("password")
    missing = []
    if not isinstance(username, str) or not username.strip():
        missing.append("username")
    # Not trimmed: a password of spaces is a password, not a missing field.
    if not isinstance(password, str) or not password:
        missing.append("password")
    if missing:
        raise InvalidDataError(fields=missing)

    result = authentication_service().login(username.strip(), password)
    return jsonify({"token": result["token"], "role": result["role"], "userId": result["user_id"]})


@user_blueprint.post("/logout")
@login_required
def logout() -> tuple[str, int]:
    """Log out: the token of the request stops working.

    Returns:
        Status 204 with no body.
    """
    authentication_service().logout(g.token)
    return "", 204


@user_blueprint.get("/me")
@login_required
def me() -> Response:
    """Return who the token belongs to.

    Returns:
        Status 200 with `{"role", "userId"}`; for a citizen also `firstName`, `lastName`,
        `email` and `iseeBand`.
    """
    description = authentication_service().describe_user(g.user)
    return jsonify({_CAMEL_CASE.get(key, key): value for key, value in description.items()})


# JSON keys of `me` (docs/conventions.md section 3.2): Python names -> camelCase.
_CAMEL_CASE = {
    "user_id": "userId",
    "first_name": "firstName",
    "last_name": "lastName",
    "isee_band": "iseeBand",
}
