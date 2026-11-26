from sqlalchemy.exc import OperationalError

from extensions import db


def test_health_returns_ok_when_database_is_reachable(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ok"}


def test_health_returns_unreachable_when_database_fails(client, app, mocker):
    with app.app_context():
        mocker.patch.object(
            db.session,
            "execute",
            side_effect=OperationalError("SELECT 1", {}, Exception("connection refused")),
        )

        response = client.get("/api/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "unreachable"}
