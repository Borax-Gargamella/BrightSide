"""Issue #49: profile (RF_GCI_13) and credentials (RF_GCI_11) endpoints on the seed data."""

from unittest.mock import patch

import pytest
from werkzeug.security import check_password_hash

from dao.citizen_dao import CitizenDAO
from errors import DataPersistenceError
from models import Citizen, IseeBand
from seed import SEED_PASSWORD, seed_database
from services.citizen.citizen_controller import PASSWORD_MESSAGE

NEW_PASSWORD = "Luna2027"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def login(client, username, password=SEED_PASSWORD):
    return client.post("/api/user/login", json={"username": username, "password": password})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def token(client, seeded):
    response = login(client, "giulia@example.com")
    assert response.status_code == 200
    return response.get_json()["token"]


def giulia(session) -> Citizen:
    session.expire_all()
    return session.query(Citizen).filter_by(first_name="Giulia", last_name="Esposito").one()


def put_credentials(client, token, **body):
    return client.put("/api/citizen/credentials", json=body, headers=bearer(token))


# RF_GCI_13: profile


def test_rf_gci_13_get_profile_returns_the_citizen_data(client, token):
    response = client.get("/api/citizen/profile", headers=bearer(token))

    assert response.status_code == 200
    assert response.get_json() == {
        "firstName": "Giulia",
        "lastName": "Esposito",
        "email": "giulia@example.com",
        "iseeBand": "LOWER_MIDDLE",
    }


def test_rf_gci_13_profile_edit_changes_user_me(client, token):
    response = client.put(
        "/api/citizen/profile",
        json={"firstName": " Giuliana ", "lastName": "Esposito Russo"},
        headers=bearer(token),
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "firstName": "Giuliana",
        "lastName": "Esposito Russo",
        "email": "giulia@example.com",
        "iseeBand": "LOWER_MIDDLE",
        "message": "Dati personali aggiornati con successo",
    }
    me = client.get("/api/user/me", headers=bearer(token)).get_json()
    assert (me["firstName"], me["lastName"]) == ("Giuliana", "Esposito Russo")


def test_rf_gci_13_other_keys_are_ignored(client, seeded, token):
    old_hash = giulia(seeded.session).credentials.password_hash

    response = client.put(
        "/api/citizen/profile",
        json={
            "firstName": "Giuliana",
            "lastName": "Esposito",
            "email": "altra@example.com",
            "iseeBand": "HIGH",
            "password": NEW_PASSWORD,
            "citizenId": 1,
        },
        headers=bearer(token),
    )

    assert response.status_code == 200
    saved = seeded.session.query(Citizen).filter_by(first_name="Giuliana").one()
    assert saved.email == saved.credentials.username == "giulia@example.com"
    assert saved.isee_band is IseeBand.LOWER_MIDDLE
    assert saved.credentials.password_hash == old_hash


def test_rf_gci_13_missing_or_too_long_names_are_refused(client, seeded, token):
    response = client.put(
        "/api/citizen/profile",
        json={"firstName": "", "lastName": "E" * 256},
        headers=bearer(token),
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Dati non validi, controllare i campi evidenziati",
        "fields": ["firstName", "lastName"],
    }
    assert giulia(seeded.session).last_name == "Esposito"


def test_rf_gci_13_empty_body_gives_400_and_writes_nothing(client, seeded, token):
    profile = client.put("/api/citizen/profile", headers=bearer(token))
    credentials = client.put("/api/citizen/credentials", headers=bearer(token))

    assert profile.status_code == 400
    assert profile.get_json()["error"]["fields"] == ["firstName", "lastName"]
    assert credentials.status_code == 400
    assert credentials.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Inserire la password attuale",
        "fields": ["currentPassword"],
    }
    saved = giulia(seeded.session)
    assert saved.email == saved.credentials.username == "giulia@example.com"
    assert check_password_hash(saved.credentials.password_hash, SEED_PASSWORD)


# RF_GCI_11: credentials


def test_rf_gci_11_new_password_works_at_login_and_the_old_one_does_not(client, token):
    response = put_credentials(
        client, token, currentPassword=SEED_PASSWORD, newPassword=NEW_PASSWORD, newEmail=None
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "email": "giulia@example.com",
        "message": "Credenziali aggiornate con successo",
    }
    assert login(client, "giulia@example.com", NEW_PASSWORD).status_code == 200
    assert login(client, "giulia@example.com", SEED_PASSWORD).status_code == 401
    # This device stays logged in.
    assert client.get("/api/citizen/profile", headers=bearer(token)).status_code == 200


def test_rf_gci_11_new_email_is_the_new_username(client, seeded, token):
    response = put_credentials(
        client, token, currentPassword=SEED_PASSWORD, newEmail=" Giulia.E@Example.com "
    )

    assert response.status_code == 200
    assert response.get_json()["email"] == "giulia.e@example.com"
    saved = giulia(seeded.session)
    assert saved.email == saved.credentials.username == "giulia.e@example.com"
    assert login(client, "giulia.e@example.com").status_code == 200
    assert login(client, "giulia@example.com").status_code == 401
    me = client.get("/api/user/me", headers=bearer(token)).get_json()
    assert me["email"] == "giulia.e@example.com"


def test_rf_gci_11_wrong_current_password_gives_400_and_keeps_the_session(client, seeded, token):
    response = put_credentials(
        client,
        token,
        currentPassword="Sbagliata1",
        newPassword=NEW_PASSWORD,
        newEmail="giulia.e@example.com",
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "La password attuale non è corretta",
        "fields": ["currentPassword"],
    }
    assert client.get("/api/citizen/profile", headers=bearer(token)).status_code == 200
    saved = giulia(seeded.session)
    assert saved.email == saved.credentials.username == "giulia@example.com"
    assert check_password_hash(saved.credentials.password_hash, SEED_PASSWORD)


@pytest.mark.parametrize(
    "password", ["Sole202", "SoleSoleSole", "20262026", 12345678, "Sole2026" * 16 + "x"]
)
def test_rf_gci_11_weak_password_gives_400_on_new_password(client, seeded, token, password):
    response = put_credentials(client, token, currentPassword=SEED_PASSWORD, newPassword=password)

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": PASSWORD_MESSAGE,
        "fields": ["newPassword"],
    }
    assert check_password_hash(giulia(seeded.session).credentials.password_hash, SEED_PASSWORD)


@pytest.mark.parametrize("email", ["aderente01@example.com", "Regione.Campania@example.com"])
def test_rf_gci_11_email_taken_gives_409_on_new_email(client, seeded, token, email):
    response = put_credentials(
        client, token, currentPassword=SEED_PASSWORD, newPassword=NEW_PASSWORD, newEmail=email
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == {
        "code": "CONFLICT",
        "message": "Indirizzo e-mail già registrato",
        "fields": ["newEmail"],
    }
    saved = giulia(seeded.session)
    assert saved.email == saved.credentials.username == "giulia@example.com"
    assert check_password_hash(saved.credentials.password_hash, SEED_PASSWORD)


def test_rf_gci_11_nothing_to_change_gives_400(client, token):
    response = put_credentials(
        client, token, currentPassword=SEED_PASSWORD, newEmail="GIULIA@example.com"
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == {
        "code": "INVALID_DATA",
        "message": "Inserire una nuova email o una nuova password",
        "fields": ["newPassword", "newEmail"],
    }


def test_rf_gci_11_refused_write_gives_500(client, seeded, token):
    with patch.object(CitizenDAO, "save_citizen", side_effect=DataPersistenceError()):
        response = put_credentials(
            client, token, currentPassword=SEED_PASSWORD, newPassword=NEW_PASSWORD
        )

    assert response.status_code == 500
    assert response.get_json()["error"]["code"] == "DATA_PERSISTENCE_ERROR"


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/api/citizen/profile"), ("PUT", "/api/citizen/profile")],
)
def test_rf_gci_13_other_roles_are_refused(client, seeded, method, path):
    token = login(client, "comune.cicciano@example.com").get_json()["token"]

    response = client.open(path, method=method, json={}, headers=bearer(token))

    assert response.status_code == 403
