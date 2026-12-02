"""Issue #15: NotFoundError in the shared error format."""

from errors import NotFoundError


def test_not_found_error_has_the_shared_format(app, client):
    @app.route("/raise/not-found")
    def raise_not_found():
        raise NotFoundError()

    response = client.get("/raise/not-found")

    assert response.status_code == 404
    assert response.get_json() == {
        "error": {"code": "NOT_FOUND", "message": "Risorsa non trovata", "fields": []}
    }
