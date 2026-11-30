"""Password hashing and generation (`docs/conventions.md` section 2.3)."""

import secrets
import string

from werkzeug.security import check_password_hash, generate_password_hash

from models.credentials import Credentials

GENERATED_PASSWORD_LENGTH = 12
"""Length of the passwords that `generate_password` creates."""

_SYMBOLS = "!@#$%&*?-_"


class CredentialsManager:
    """Generates passwords and hashes them with a salt, for the admin, region and citizen flows.

    The password is never stored or logged: only its salted hash goes in `Credentials`.
    """

    def hash_password(self, password: str) -> str:
        """Return the salted hash of a password (`werkzeug.security`, scrypt)."""
        return generate_password_hash(password)

    def check_password(self, credentials: Credentials, password: str) -> bool:
        """Tell whether the password matches the hash in the credentials."""
        return check_password_hash(credentials.password_hash, password)

    def generate_password(self) -> str:
        """Return a random password of 12 characters, from `secrets`.

        It has at least one upper-case letter, one lower-case letter, one digit and one
        symbol.
        """
        groups = (string.ascii_uppercase, string.ascii_lowercase, string.digits, _SYMBOLS)
        alphabet = "".join(groups)
        characters = [secrets.choice(group) for group in groups]
        characters += [
            secrets.choice(alphabet) for _ in range(GENERATED_PASSWORD_LENGTH - len(groups))
        ]
        secrets.SystemRandom().shuffle(characters)
        return "".join(characters)
