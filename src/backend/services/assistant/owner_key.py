"""The key a conversation is found by, the user id never reaching the database (`RNF_LE_5`).

One user has one conversation, and what finds it again is this key: the HMAC-SHA256 of the user id
with the secret of the deployment, written in hexadecimal. The same id always gives the same key,
and only someone holding the secret can work it out again, which is what keeps the id itself out
of the database.
"""

import hashlib
import hmac


def owner_key(user_id: int | str, secret: str) -> str:
    """The HMAC-SHA256 of the user id, the key the conversation of that user is found by.

    Args:
        user_id: The id of the user, a number or a string; it is never stored itself.
        secret: The secret of the deployment, the one the tokens are signed with too.

    Returns:
        str: The digest in hexadecimal, 64 characters, the same for the same id and secret.

    Raises:
        ValueError: The secret is empty, every user then sharing one single key.
    """
    if not secret:
        raise ValueError("the secret of the deployment is empty")
    digest = hmac.new(secret.encode("utf-8"), str(user_id).encode("utf-8"), hashlib.sha256)
    return digest.hexdigest()
