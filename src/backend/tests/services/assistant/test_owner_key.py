"""The key a conversation is found by: the HMAC of the user id, the id never being stored."""

import hashlib
import hmac

import pytest

from services.assistant.owner_key import owner_key

SECRET = "test-secret"
OTHER_SECRET = "another-secret"
USER = 20260731
OTHER_USER = 20260732


def _hmac(user_id, secret):
    """The same key, worked out here with the plain HMAC of the standard library.

    Args:
        user_id: The id of the user, as the service passes it.
        secret: The secret of the deployment.

    Returns:
        The digest in hexadecimal.
    """
    return hmac.new(
        secret.encode("utf-8"), str(user_id).encode("utf-8"), hashlib.sha256
    ).hexdigest()


def test_owner_key_is_stable_and_hexadecimal():
    key = owner_key(USER, SECRET)

    assert key == _hmac(USER, SECRET)
    assert key == owner_key(USER, SECRET), "the same user and secret always give the same key"
    assert len(key) == 64
    assert all(character in "0123456789abcdef" for character in key)


def test_owner_key_changes_with_the_user_and_with_the_secret():
    assert owner_key(USER, SECRET) != owner_key(OTHER_USER, SECRET)
    assert owner_key(USER, SECRET) != owner_key(USER, OTHER_SECRET)
    assert owner_key(str(USER), SECRET) == owner_key(USER, SECRET)


def test_owner_key_of_an_empty_secret_raises():
    with pytest.raises(ValueError):
        owner_key(USER, "")
