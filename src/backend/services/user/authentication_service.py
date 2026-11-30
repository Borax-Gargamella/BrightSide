"""Login, logout and access token check (RF_GU_1, RF_GU_4).

Token rules: `docs/conventions.md` section 3.4.
"""

import secrets
import threading
import time
from collections.abc import Callable
from datetime import timedelta

from itsdangerous import BadSignature, URLSafeSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from dao.user_dao_interface import UserDAOInterface
from errors import BrightSideError, ForbiddenError, UnauthorizedError
from models.credentials import Role

TOKEN_LIFETIME = timedelta(days=30)
"""How long an access token stays valid after login."""

INVALID_CREDENTIALS_MESSAGE = "Credenziali non valide"
DISABLED_ACCOUNT_MESSAGE = "Account disabilitato"
EXPIRED_SESSION_MESSAGE = "Sessione scaduta, effettuare di nuovo l'accesso"

# Separates the access tokens from anything else signed with the same SECRET_KEY.
_TOKEN_SALT = "brightside-access-token"

# Checked when the username is unknown, so that the answer takes as long as for a wrong
# password and does not reveal which usernames exist.
_DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_urlsafe(16))


class AuthenticationService:
    """Logs users in and out and checks their access tokens.

    A token is the signed JSON `{credentialsId, role, userId, exp, jti}`. The backend keeps
    no sessions: the only state is the deny list of the tokens that were logged out, kept in
    memory until they expire. It is empty again after a restart (section 3.4).

    Attributes:
        dao: Persistence interface of the User Management subsystem.
    """

    def __init__(
        self,
        dao: UserDAOInterface,
        secret_key: str,
        lifetime: timedelta = TOKEN_LIFETIME,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """Create the service.

        Args:
            dao: Where the credentials and the profile ids are read.
            secret_key: The `SECRET_KEY` that signs the tokens.
            lifetime: How long a token stays valid.
            clock: Current time in seconds since the epoch; the tests pass a fake one.

        Raises:
            ValueError: `secret_key` is empty.
        """
        if not secret_key:
            raise ValueError("SECRET_KEY is not set: the access tokens cannot be signed")
        self.dao = dao
        self._serializer = URLSafeSerializer(secret_key, salt=_TOKEN_SALT)
        self._lifetime = lifetime.total_seconds()
        self._clock = clock
        self._denied: dict[str, float] = {}
        self._lock = threading.Lock()

    def login(self, username: str, password: str) -> dict:
        """Check the credentials and return a new access token (RF_GU_1).

        Args:
            username: The username, that is the e-mail of the account.
            password: The password in clear text; it is only compared with the stored hash.

        Returns:
            `{"token", "role", "user_id"}`: `role` is the name of the `Role`, `user_id` the id
            of the profile (None for the admin).

        Raises:
            UnauthorizedError: Unknown username or wrong password, with the same message.
            ForbiddenError: The account is disabled.
            BrightSideError: The credentials of a role other than the admin have no profile,
                so the database is inconsistent; no token is issued.
        """
        credentials = self.dao.find_credentials(username)
        stored_hash = credentials.password_hash if credentials else _DUMMY_PASSWORD_HASH
        password_matches = check_password_hash(stored_hash, password)
        if credentials is None or not password_matches:
            raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE)
        if not credentials.active:
            raise ForbiddenError(DISABLED_ACCOUNT_MESSAGE)

        user_id = self.dao.find_profile_id(credentials.id, credentials.role)
        # Only the admin has no profile (section 3.1): a token without the profile id would
        # be accepted by every endpoint of the role and point to nothing.
        if user_id is None and credentials.role != Role.ADMIN:
            raise BrightSideError()
        token = self._serializer.dumps(
            {
                "credentialsId": credentials.id,
                "role": credentials.role.value,
                "userId": user_id,
                "exp": self._clock() + self._lifetime,
                "jti": secrets.token_urlsafe(8),
            }
        )
        return {"token": token, "role": credentials.role.value, "user_id": user_id}

    def logout(self, token: str) -> None:
        """Make a token unusable until it would expire (RF_GU_4).

        Args:
            token: A token accepted by `verify_token`.

        Raises:
            UnauthorizedError: The token is not valid.
        """
        payload = self._read(token)
        with self._lock:
            now = self._clock()
            for denied, expires in list(self._denied.items()):
                if expires <= now:
                    del self._denied[denied]
            self._denied[token] = payload["exp"]

    def verify_token(self, token: str) -> dict:
        """Return who a token belongs to.

        Args:
            token: The token sent in the `Authorization` header.

        Returns:
            `{"credentials_id", "role", "user_id"}`, with `role` as a `Role`.

        Raises:
            UnauthorizedError: The token is malformed, forged, expired or logged out.
        """
        payload = self._read(token)
        return {
            "credentials_id": payload["credentialsId"],
            "role": Role(payload["role"]),
            "user_id": payload["userId"],
        }

    def describe_user(self, user: dict) -> dict:
        """Return what the clients show about the logged-in user (`GET /api/user/me`).

        Args:
            user: The result of `verify_token`.

        Returns:
            `{"role", "user_id"}`, with `role` as the name of the `Role`. For a citizen also
            `first_name`, `last_name`, `email`, `municipality` and `province`, for the
            profile card of the app.
        """
        description = {"role": user["role"].value, "user_id": user["user_id"]}
        if user["role"] == Role.CITIZEN and user["user_id"] is not None:
            summary = self.dao.find_citizen_summary(user["user_id"])
            if summary is not None:
                description.update(summary)
        return description

    def _read(self, token: str) -> dict:
        """Check the signature, the expiry and the deny list, and return the payload."""
        try:
            payload = self._serializer.loads(token)
            expires = float(payload["exp"])
            Role(payload["role"])
            if "credentialsId" not in payload or "userId" not in payload:
                raise KeyError("credentialsId or userId")
        except (BadSignature, KeyError, TypeError, ValueError) as error:
            raise UnauthorizedError() from error
        if expires <= self._clock():
            raise UnauthorizedError(EXPIRED_SESSION_MESSAGE)
        with self._lock:
            if token in self._denied:
                raise UnauthorizedError()
        return payload
