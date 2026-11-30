"""Decorators that protect the endpoints with the access token (`docs/conventions.md` 3.4).

Usage::

    @blueprint.get("/campaigns")
    @role_required(Role.MUNICIPALITY)
    def list_campaigns():
        municipality_id = g.user["user_id"]
"""

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import current_app, g, request

from errors import ForbiddenError, UnauthorizedError
from models.credentials import Role
from services.user.authentication_service import AuthenticationService

SERVICE_KEY = "authentication_service"
"""Key of the `AuthenticationService` in `app.extensions`, set by `create_app`."""


def authentication_service() -> AuthenticationService:
    """Return the application's `AuthenticationService`, the one that owns the deny list."""
    return current_app.extensions[SERVICE_KEY]


def bearer_token() -> str:
    """Return the token of the `Authorization: Bearer <token>` header.

    Raises:
        UnauthorizedError: The header is missing or not a Bearer token.
    """
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError()
    return token.strip()


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Let the request through only with a valid token.

    Stores `{"credentials_id", "role", "user_id"}` in `flask.g.user` and the token in
    `flask.g.token`.

    Raises:
        UnauthorizedError: No token, or a token that is not valid.
    """

    @wraps(view)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        token = bearer_token()
        g.user = authentication_service().verify_token(token)
        g.token = token
        return view(*args, **kwargs)

    return wrapper


def role_required(*roles: Role) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Let the request through only with a valid token of one of `roles`.

    Args:
        roles: The roles allowed to call the endpoint.

    Raises:
        UnauthorizedError: No token, or a token that is not valid.
        ForbiddenError: The token belongs to another role.
    """

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def check_role(*args: Any, **kwargs: Any) -> Any:
            if g.user["role"] not in roles:
                raise ForbiddenError()
            return view(*args, **kwargs)

        return login_required(check_role)

    return decorator
