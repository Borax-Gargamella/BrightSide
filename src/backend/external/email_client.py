"""E-mail connector on the Brevo transactional e-mail HTTP API (`RF_GCO_3`, issue #75).

Brevo API: https://developers.brevo.com/reference/sendtransacemail

The SMTP relay of Brevo is not used: one HTTPS call carries one message per recipient.
"""

import logging
import os

import requests

from errors import ExternalServiceError
from external.email_client_interface import EmailClientInterface

logger = logging.getLogger(__name__)

SEND_URL = "https://api.brevo.com/v3/smtp/email"

SERVICE_NAME = "email"
"""Value of `ExternalServiceError.service` for this connector."""

TIMEOUT_SECONDS = 15
"""Seconds to wait for the connection to Brevo and for each read (issue #75)."""

API_KEY_VARIABLE = "EMAIL_API_KEY"
"""Environment variable with the key of the Brevo transactional e-mail API."""

SENDER_VARIABLE = "EMAIL_SENDER"
"""Environment variable with the sender address, verified on Brevo."""

SENDER_NAME = "BrightSide"
"""Name shown as the sender of every e-mail."""

MAX_RECIPIENTS_PER_CALL = 100
"""Recipients sent in one call to Brevo; more recipients take more calls, one after another."""


class EmailClient(EmailClientInterface):
    """E-mail connector that calls the Brevo transactional e-mail API.

    Attributes:
        api_key: The key of the Brevo API; empty when not configured.
        sender: The sender address; empty when not configured.
    """

    def __init__(self, api_key: str | None = None, sender: str | None = None) -> None:
        """Create the connector; missing settings do not stop the application.

        Args:
            api_key: The key of the Brevo API. When None, `EMAIL_API_KEY` is used.
            sender: The sender address, verified on Brevo. When None, `EMAIL_SENDER` is
                used.
        """
        configured_key = api_key if api_key is not None else os.environ.get(API_KEY_VARIABLE)
        configured_sender = sender if sender is not None else os.environ.get(SENDER_VARIABLE)
        self.api_key = (configured_key or "").strip()
        self.sender = (configured_sender or "").strip()

    def send(self, recipients: list[str], subject: str, text: str) -> None:
        """Send the same e-mail to every recipient, each in a message of their own.

        The recipients are sent in batches of `MAX_RECIPIENTS_PER_CALL`, each batch in one
        call with one `messageVersions` item per recipient. The first batch that fails stops
        the sending: the batches before it have been sent.

        Args:
            recipients: The e-mail addresses.
            subject: The subject of the e-mail.
            text: The body of the e-mail, plain text.

        Raises:
            ExternalServiceError: `EMAIL_API_KEY` or `EMAIL_SENDER` is not set (Brevo is not
                called), or Brevo cannot be reached, does not answer within
                `TIMEOUT_SECONDS`, redirects, or answers with an HTTP error.
        """
        if not recipients:
            return
        missing = [
            name
            for name, value in ((API_KEY_VARIABLE, self.api_key), (SENDER_VARIABLE, self.sender))
            if not value
        ]
        if missing:
            logger.warning("E-mail API not configured: %s not set", ", ".join(missing))
            raise ExternalServiceError(SERVICE_NAME)
        headers = {"api-key": self.api_key, "accept": "application/json"}
        # The logs never get the addresses, the sender, the subject, the text or the key
        # (RNF_LE_5). For the same reason the errors are raised `from None`.
        for start in range(0, len(recipients), MAX_RECIPIENTS_PER_CALL):
            batch = recipients[start : start + MAX_RECIPIENTS_PER_CALL]
            try:
                response = requests.post(
                    SEND_URL,
                    json=self._payload(batch, subject, text),
                    headers=headers,
                    timeout=TIMEOUT_SECONDS,
                    # A redirect would send the key and the addresses to another address.
                    allow_redirects=False,
                )
            except requests.RequestException as error:
                logger.warning("E-mail API request failed: %s", type(error).__name__)
                raise ExternalServiceError(SERVICE_NAME) from None
            if not 200 <= response.status_code < 300:
                logger.warning("E-mail API answered HTTP %s", response.status_code)
                raise ExternalServiceError(SERVICE_NAME)

    def _payload(self, recipients: list[str], subject: str, text: str) -> dict:
        """Return the body of one Brevo call: one message version per recipient."""
        return {
            "sender": {"name": SENDER_NAME, "email": self.sender},
            "subject": subject,
            "textContent": text,
            "messageVersions": [{"to": [{"email": recipient}]} for recipient in recipients],
        }
