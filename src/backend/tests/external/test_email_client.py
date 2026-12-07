"""Issue #75: e-mail connector on the Brevo transactional API (RF_GCO_3).

Every HTTP call is mocked: no test reaches Brevo. The key and the sender are fake values.
"""

import logging

import pytest
import requests

from errors import ExternalServiceError
from external import email_client
from external.email_client import (
    API_KEY_VARIABLE,
    MAX_RECIPIENTS_PER_CALL,
    SEND_URL,
    SENDER_NAME,
    SENDER_VARIABLE,
    SERVICE_NAME,
    TIMEOUT_SECONDS,
    EmailClient,
)

API_KEY = "fake-brevo-key"
SENDER = "mittente@example.com"
SUBJECT = "Campagna Prova annullata"
TEXT = "La campagna Prova del Comune di Esempio è stata annullata."


@pytest.fixture
def post(mocker):
    return mocker.patch(
        "external.email_client.requests.post", return_value=mocker.Mock(status_code=201)
    )


def _client():
    return EmailClient(api_key=API_KEY, sender=SENDER)


def _recipients(count):
    return [f"aderente{number}@example.com" for number in range(count)]


def test_rf_gco_3_email_client_sends_one_version_per_recipient(post):
    recipients = ["anna@example.com", "bruno@example.com"]

    _client().send(recipients, SUBJECT, TEXT)

    post.assert_called_once_with(
        SEND_URL,
        json={
            "sender": {"name": SENDER_NAME, "email": SENDER},
            "subject": SUBJECT,
            "textContent": TEXT,
            "messageVersions": [
                {"to": [{"email": "anna@example.com"}]},
                {"to": [{"email": "bruno@example.com"}]},
            ],
        },
        headers={"api-key": API_KEY, "accept": "application/json"},
        timeout=TIMEOUT_SECONDS,
        allow_redirects=False,
    )
    assert TIMEOUT_SECONDS == 15
    assert SEND_URL == "https://api.brevo.com/v3/smtp/email"


def test_rf_gco_3_email_client_splits_many_recipients_in_batches(post):
    recipients = _recipients(2 * MAX_RECIPIENTS_PER_CALL + 1)

    _client().send(recipients, SUBJECT, TEXT)

    sent = [
        [version["to"][0]["email"] for version in call.kwargs["json"]["messageVersions"]]
        for call in post.call_args_list
    ]
    assert [len(batch) for batch in sent] == [MAX_RECIPIENTS_PER_CALL, MAX_RECIPIENTS_PER_CALL, 1]
    assert [email for batch in sent for email in batch] == recipients
    assert all(
        len(version["to"]) == 1
        for call in post.call_args_list
        for version in call.kwargs["json"]["messageVersions"]
    )


def test_rf_gco_3_email_client_failed_batch_stops_the_sending(post, mocker):
    post.side_effect = [mocker.Mock(status_code=201), mocker.Mock(status_code=500)]

    with pytest.raises(ExternalServiceError):
        _client().send(_recipients(3 * MAX_RECIPIENTS_PER_CALL), SUBJECT, TEXT)

    assert post.call_count == 2


@pytest.mark.parametrize("status_code", [302, 400, 401, 429, 500])
def test_rf_gco_3_email_client_http_error_is_an_external_service_error(post, mocker, status_code):
    post.return_value = mocker.Mock(status_code=status_code)

    with pytest.raises(ExternalServiceError) as raised:
        _client().send(["anna@example.com"], SUBJECT, TEXT)

    assert raised.value.service == SERVICE_NAME == "email"
    assert raised.value.status == 503


@pytest.mark.parametrize(
    "error", [requests.Timeout("slow"), requests.ConnectionError("down")], ids=["timeout", "down"]
)
def test_rf_gco_3_email_client_timeout_or_connection_error_is_an_external_service_error(
    post, error
):
    post.side_effect = error

    with pytest.raises(ExternalServiceError) as raised:
        _client().send(["anna@example.com"], SUBJECT, TEXT)

    assert raised.value.service == SERVICE_NAME
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__


def test_rf_gco_3_email_client_reads_key_and_sender_from_the_environment(post, monkeypatch):
    monkeypatch.setenv(API_KEY_VARIABLE, f"  {API_KEY} ")
    monkeypatch.setenv(SENDER_VARIABLE, f" {SENDER}\n")

    client = EmailClient()
    client.send(["anna@example.com"], SUBJECT, TEXT)

    assert (client.api_key, client.sender) == (API_KEY, SENDER)
    assert post.call_args.kwargs["headers"]["api-key"] == API_KEY
    assert post.call_args.kwargs["json"]["sender"] == {"name": SENDER_NAME, "email": SENDER}
    assert (API_KEY_VARIABLE, SENDER_VARIABLE) == ("EMAIL_API_KEY", "EMAIL_SENDER")


@pytest.mark.parametrize(
    ("api_key", "sender", "missing"),
    [
        (None, SENDER, "EMAIL_API_KEY"),
        (API_KEY, None, "EMAIL_SENDER"),
        ("   ", "", "EMAIL_API_KEY, EMAIL_SENDER"),
    ],
    ids=["no-key", "no-sender", "blank-both"],
)
def test_rf_gco_3_email_client_without_key_or_sender_does_not_call_the_api(
    post, monkeypatch, caplog, api_key, sender, missing
):
    monkeypatch.delenv(API_KEY_VARIABLE, raising=False)
    monkeypatch.delenv(SENDER_VARIABLE, raising=False)
    caplog.set_level(logging.WARNING, logger=email_client.__name__)

    with pytest.raises(ExternalServiceError) as raised:
        EmailClient(api_key=api_key, sender=sender).send(["anna@example.com"], SUBJECT, TEXT)

    assert raised.value.service == SERVICE_NAME
    post.assert_not_called()
    assert caplog.messages == [f"E-mail API not configured: {missing} not set"]


@pytest.mark.parametrize(
    "outcome",
    ["sent", "http-error", "timeout"],
)
def test_rf_gco_3_email_client_logs_never_hold_the_addresses(post, mocker, caplog, outcome):
    if outcome == "http-error":
        post.return_value = mocker.Mock(status_code=400)
    elif outcome == "timeout":
        post.side_effect = requests.Timeout(f"{SEND_URL} with anna@example.com and {API_KEY}")
    caplog.set_level(logging.DEBUG)
    recipients = ["anna@example.com", "bruno@example.com"]

    try:
        _client().send(recipients, SUBJECT, TEXT)
    except ExternalServiceError as error:
        assert str(error) == ExternalServiceError.message

    logged = caplog.text
    for secret in [*recipients, SENDER, API_KEY, SUBJECT, TEXT]:
        assert secret not in logged


def test_rf_gco_3_email_client_without_recipients_sends_nothing(post):
    EmailClient(api_key="", sender="").send([], SUBJECT, TEXT)

    post.assert_not_called()
