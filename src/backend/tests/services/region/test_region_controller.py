"""Issues #14 and #35: `RegionController` delegates to the Region Management DAO and services."""

from types import SimpleNamespace
from unittest.mock import create_autospec, patch

from dao.region_dao_interface import RegionDAOInterface
from services.region.region_controller import RegionController
from services.user.user_controller import UserController


def test_get_authenticated_municipality_returns_the_dao_result():
    dao = create_autospec(RegionDAOInterface, instance=True)
    municipality = SimpleNamespace(id=7, name="Cicciano")
    dao.get_authenticated_municipality.return_value = municipality

    assert RegionController(dao).get_authenticated_municipality(7) is municipality
    dao.get_authenticated_municipality.assert_called_once_with(7)


# Issue #15: the municipality of a property.


def test_rf_gci_1_get_municipality_reads_it_by_id():
    dao = create_autospec(RegionDAOInterface, instance=True)
    municipality = SimpleNamespace(id=7, name="Cicciano")
    dao.get_authenticated_municipality.return_value = municipality

    assert RegionController(dao).get_municipality(7) is municipality
    dao.get_authenticated_municipality.assert_called_once_with(7)


def test_rf_gci_1_list_municipalities_gives_id_name_and_province_only():
    dao = create_autospec(RegionDAOInterface, instance=True)
    dao.list_municipalities.return_value = [
        SimpleNamespace(
            id=1,
            name="Cicciano",
            province="NA",
            email="comune.cicciano@example.com",
            credentials=SimpleNamespace(password_hash="secret"),
        )
    ]

    assert RegionController(dao).list_municipalities() == [
        {"id": 1, "name": "Cicciano", "province": "NA"}
    ]


# Issue #35: installers of UC_GR_4.


def test_rf_gr_4_register_installer_delegates_to_the_service():
    dao = create_autospec(RegionDAOInterface, instance=True)
    user_controller = create_autospec(UserController, instance=True)
    controller = RegionController(dao, user_controller)
    outcome = {"installer_id": 3, "username": "a@pec.it", "password": "p", "message": "ok"}

    with patch.object(
        controller.registration_service, "register_installer", return_value=outcome
    ) as register:
        assert controller.register_installer({"company_name": "A"}, 7) is outcome

    register.assert_called_once_with({"company_name": "A"}, 7)
    assert controller.registration_service.user_controller is user_controller


def test_rf_gr_4_list_installers_gives_no_credentials():
    dao = create_autospec(RegionDAOInterface, instance=True)
    dao.list_installers.return_value = [
        SimpleNamespace(
            id=1,
            company_name="SoleSud S.r.l.",
            vat_number="01234567890",
            certified_email="solesud@pec.example.com",
            contact_person="Vincenzo",
            operating_area="Campania",
            credentials=SimpleNamespace(password_hash="secret"),
        )
    ]

    installers = RegionController(dao).list_installers(7)

    dao.list_installers.assert_called_once_with(7)
    assert installers == [
        {
            "id": 1,
            "company_name": "SoleSud S.r.l.",
            "vat_number": "01234567890",
            "certified_email": "solesud@pec.example.com",
            "contact_person": "Vincenzo",
            "operating_area": "Campania",
        }
    ]
