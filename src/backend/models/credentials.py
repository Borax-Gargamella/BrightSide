"""Login credentials shared by every kind of user (`docs/conventions.md` section 2.2)."""

import enum

from sqlalchemy import Boolean, Enum, String, true
from sqlalchemy.orm import Mapped, mapped_column

from extensions import db


class Role(enum.Enum):
    """Role of the account, checked by the backend on every request (SDD 3.2.2)."""

    CITIZEN = "CITIZEN"
    MUNICIPALITY = "MUNICIPALITY"
    INSTALLER = "INSTALLER"
    REGION = "REGION"
    ADMIN = "ADMIN"


class Credentials(db.Model):
    """Username and password hash of one account.

    The password is never stored in clear text: `password_hash` holds a salted hash
    (`werkzeug.security.generate_password_hash`).
    """

    __tablename__ = "credentials"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role, name="role"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
