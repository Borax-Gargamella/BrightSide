"""Entity models from the RAD class diagram (`docs/conventions.md` section 2.2).

Importing this package registers every model on `db.metadata`, which the migrations need.
"""

from models.citizen import Citizen, IseeBand
from models.credentials import Credentials, Role
from models.installer import Installer
from models.municipality import Municipality
from models.region import Region

__all__ = [
    "Citizen",
    "Credentials",
    "Installer",
    "IseeBand",
    "Municipality",
    "Region",
    "Role",
]
