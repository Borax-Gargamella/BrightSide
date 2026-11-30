"""Errors added by issue #12 for login and roles."""

import pytest

from app import create_app
from config import TestConfig
from errors import BrightSideError, ForbiddenError, UnauthorizedError


@pytest.mark.parametrize(
    ("error_class", "status", "code", "message"),
    [
        (UnauthorizedError, 401, "UNAUTHORIZED", "Autenticazione richiesta"),
        (ForbiddenError, 403, "FORBIDDEN", "Operazione non consentita"),
    ],
)
def test_rf_gu_1_auth_errors_have_their_status_code_and_message(error_class, status, code, message):
    app = create_app(TestConfig)

    @app.get("/raise")
    def raise_error():
        raise error_class()

    response = app.test_client().get("/raise")

    assert issubclass(error_class, BrightSideError)
    assert response.status_code == status
    assert response.get_json() == {"error": {"code": code, "message": message, "fields": []}}
