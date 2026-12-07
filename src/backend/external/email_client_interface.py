"""Interface of the e-mail connector (`docs/conventions.md` section 1.2, `RNF_IN_4`)."""

from abc import ABC, abstractmethod


class EmailClientInterface(ABC):
    """Plain-text e-mails to the users, for example to the members of a cancelled campaign.

    Used for RF_GCO_3 (issue #75).
    """

    @abstractmethod
    def send(self, recipients: list[str], subject: str, text: str) -> None:
        """Send the same e-mail to every recipient, each in a message of their own.

        No recipient sees the addresses of the others. Nothing is sent without recipients.

        Args:
            recipients: The e-mail addresses.
            subject: The subject of the e-mail.
            text: The body of the e-mail, plain text.

        Raises:
            ExternalServiceError: The e-mail service is not configured, fails, does not answer
                in time, or refuses the e-mails; some recipients may have been sent theirs.
        """
