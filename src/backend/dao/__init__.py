"""DAOs and their interfaces: one per subsystem (SDD 3.2.2, `docs/conventions.md` 1.1)."""

from dao.admin_dao import AdminDAO
from dao.admin_dao_interface import AdminDAOInterface
from dao.assistant_dao import AssistantDAO
from dao.assistant_dao_interface import AssistantDAOInterface
from dao.base import transaction
from dao.citizen_dao import CitizenDAO
from dao.citizen_dao_interface import CitizenDAOInterface
from dao.installer_dao import InstallerDAO
from dao.installer_dao_interface import InstallerDAOInterface
from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import MunicipalityDAOInterface
from dao.region_dao import RegionDAO
from dao.region_dao_interface import RegionDAOInterface
from dao.user_dao import UserDAO
from dao.user_dao_interface import UserDAOInterface

__all__ = [
    "AdminDAO",
    "AdminDAOInterface",
    "AssistantDAO",
    "AssistantDAOInterface",
    "CitizenDAO",
    "CitizenDAOInterface",
    "InstallerDAO",
    "InstallerDAOInterface",
    "MunicipalityDAO",
    "MunicipalityDAOInterface",
    "RegionDAO",
    "RegionDAOInterface",
    "UserDAO",
    "UserDAOInterface",
    "transaction",
]
