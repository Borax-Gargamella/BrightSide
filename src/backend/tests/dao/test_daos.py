from abc import ABC

import pytest

import dao
from extensions import db

SUBSYSTEMS = ["User", "Admin", "Citizen", "Municipality", "Region", "Installer", "Assistant"]


@pytest.mark.parametrize("name", SUBSYSTEMS)
def test_each_subsystem_has_an_abstract_interface_and_its_dao(name):
    interface = getattr(dao, f"{name}DAOInterface")
    implementation = getattr(dao, f"{name}DAO")

    assert issubclass(interface, ABC)
    assert issubclass(implementation, interface)


@pytest.mark.parametrize("name", SUBSYSTEMS)
def test_dao_uses_the_flask_sqlalchemy_session_by_default(app, name):
    with app.app_context():
        assert getattr(dao, f"{name}DAO")().session is db.session


def test_dao_uses_the_session_it_is_given():
    session = object()

    assert dao.MunicipalityDAO(session).session is session
