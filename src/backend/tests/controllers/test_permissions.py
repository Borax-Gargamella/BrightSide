"""Issue #34 (RNF_AF_2): role and ownership checks of every API route, on the seed data.

`ROUTES` lists every route of `app.url_map` with the roles allowed to call it, or `PUBLIC`
(`docs/conventions.md` 3.5). A route that is not in the table makes the first test fail: a
pull request that adds a route adds its row here, and its row to `OWNERSHIP` when the path
has an id.
"""

import datetime
import re
from collections.abc import Callable

import pytest

from models import Campaign, Credentials, EnergySheet, Lot, LotStatus, Municipality, Property
from models.credentials import Role
from models.region import Region
from seed import SEED_PASSWORD, seed_database
from services.citizen.citizen_controller import CAMPAIGN_NOT_AVAILABLE_MESSAGE
from services.installer.campaign_lot_view_service import CAMPAIGN_OUTSIDE_AREA_MESSAGE
from services.installer.offer_submission_service import LOT_OUTSIDE_AREA_MESSAGE
from services.municipality.municipality_controller import (
    CAMPAIGN_NOT_OWNED_MESSAGE,
    LOT_NOT_OWNED_MESSAGE,
)
from services.region.region_controller import MUNICIPALITY_NOT_AVAILABLE_MESSAGE

PUBLIC = "PUBLIC"
"""Value of `ROUTES` for a route called with no token."""

ANY_ROLE = frozenset(Role)
"""Value of `ROUTES` for a route with `@login_required`: every role may call it."""

CITIZEN = frozenset({Role.CITIZEN})
MUNICIPALITY = frozenset({Role.MUNICIPALITY})
INSTALLER = frozenset({Role.INSTALLER})
REGION = frozenset({Role.REGION})
ADMIN = frozenset({Role.ADMIN})

PUBLIC_ROUTES = frozenset(
    {
        ("GET", "/api/health"),
        ("POST", "/api/user/login"),
        ("POST", "/api/citizen/registration"),
    }
)
"""The routes with no token of `docs/conventions.md` 3.5."""

ROUTES: dict[tuple[str, str], str | frozenset[Role]] = {
    # health
    ("GET", "/api/health"): PUBLIC,
    # user
    ("POST", "/api/user/login"): PUBLIC,
    ("POST", "/api/user/logout"): ANY_ROLE,
    ("GET", "/api/user/me"): ANY_ROLE,
    # citizen
    ("GET", "/api/citizen/campaigns"): CITIZEN,
    ("GET", "/api/citizen/campaigns/<int:campaign_id>"): CITIZEN,
    ("POST", "/api/citizen/enrollments"): CITIZEN,
    ("GET", "/api/citizen/enrollments"): CITIZEN,
    ("GET", "/api/citizen/energy-sheets"): CITIZEN,
    ("POST", "/api/citizen/registration"): PUBLIC,
    ("PUT", "/api/citizen/profile/isee-band"): CITIZEN,
    ("GET", "/api/citizen/profile"): CITIZEN,
    ("PUT", "/api/citizen/profile"): CITIZEN,
    ("PUT", "/api/citizen/credentials"): CITIZEN,
    ("GET", "/api/citizen/properties"): CITIZEN,
    ("POST", "/api/citizen/properties"): CITIZEN,
    ("PUT", "/api/citizen/properties/<int:property_id>"): CITIZEN,
    ("DELETE", "/api/citizen/properties/<int:property_id>"): CITIZEN,
    ("PUT", "/api/citizen/properties/<int:property_id>/consumption"): CITIZEN,
    ("GET", "/api/citizen/properties/<int:property_id>/plant"): CITIZEN,
    ("GET", "/api/citizen/properties/<int:property_id>/energy-sheet/summary"): CITIZEN,
    ("POST", "/api/citizen/properties/<int:property_id>/energy-sheet"): CITIZEN,
    ("GET", "/api/citizen/energy-sheets/<int:energy_sheet_id>"): CITIZEN,
    ("GET", "/api/citizen/municipalities"): CITIZEN,
    # municipality
    ("GET", "/api/municipality/packages"): MUNICIPALITY,
    ("POST", "/api/municipality/campaigns"): MUNICIPALITY,
    ("GET", "/api/municipality/campaigns"): MUNICIPALITY,
    ("PUT", "/api/municipality/campaigns/<int:campaign_id>"): MUNICIPALITY,
    ("POST", "/api/municipality/campaigns/<int:campaign_id>/cancellation"): MUNICIPALITY,
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/enrollments"): MUNICIPALITY,
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/map"): MUNICIPALITY,
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/statistics"): MUNICIPALITY,
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/lots"): MUNICIPALITY,
    ("POST", "/api/municipality/campaigns/<int:campaign_id>/lots"): MUNICIPALITY,
    ("PUT", "/api/municipality/lots/<int:lot_id>"): MUNICIPALITY,
    ("DELETE", "/api/municipality/lots/<int:lot_id>"): MUNICIPALITY,
    # installer
    ("GET", "/api/installer/profile"): INSTALLER,
    ("GET", "/api/installer/campaigns"): INSTALLER,
    ("GET", "/api/installer/campaigns/<int:campaign_id>/lots"): INSTALLER,
    ("GET", "/api/installer/lots/<int:lot_id>/offer"): INSTALLER,
    ("POST", "/api/installer/lots/<int:lot_id>/offer"): INSTALLER,
    ("PUT", "/api/installer/lots/<int:lot_id>/offer"): INSTALLER,
    ("DELETE", "/api/installer/lots/<int:lot_id>/offer"): INSTALLER,
    # region
    ("POST", "/api/region/installers"): REGION,
    ("GET", "/api/region/installers"): REGION,
    ("POST", "/api/region/municipalities"): REGION,
    ("GET", "/api/region/municipalities"): REGION,
    ("PUT", "/api/region/municipalities/<int:municipality_id>"): REGION,
    ("POST", "/api/region/municipalities/<int:municipality_id>/credentials"): REGION,
    ("POST", "/api/region/municipalities/<int:municipality_id>/disable"): REGION,
    ("POST", "/api/region/municipalities/<int:municipality_id>/enable"): REGION,
    # admin
    ("POST", "/api/admin/regions"): ADMIN,
    ("GET", "/api/admin/regions"): ADMIN,
    ("PUT", "/api/admin/regions/<int:region_id>"): ADMIN,
    ("POST", "/api/admin/regions/<int:region_id>/credentials"): ADMIN,
    # assistant
    ("PUT", "/api/assistant/conversation"): CITIZEN,
    ("POST", "/api/assistant/conversation/questions"): CITIZEN,
    ("DELETE", "/api/assistant/conversation/messages"): CITIZEN,
    ("GET", "/api/assistant/faqs"): CITIZEN,
    ("GET", "/api/assistant/contacts"): CITIZEN,
    ("GET", "/api/assistant/sources/<int:content_id>"): CITIZEN,
}
"""Every route of the app, `(method, rule)`, with the roles allowed to call it."""

ACCOUNTS = {
    Role.CITIZEN: "giulia@example.com",
    Role.MUNICIPALITY: "comune.cicciano@example.com",
    Role.INSTALLER: "solesud@example.com",
    Role.REGION: "regione.campania@example.com",
    Role.ADMIN: "admin@example.com",
}
"""One seed account per role; the password of every one is `SEED_PASSWORD`."""

UNKNOWN_ID = 999999
"""Id put in every path argument by the role table: no seed row has it."""

FORBIDDEN_BODY = {"code": "FORBIDDEN", "message": "Operazione non consentita", "fields": []}
"""Error body of `@role_required` for a token of another role (`docs/conventions.md` 4.1)."""


def _campaign_id(session, name: str) -> int:
    return session.query(Campaign).filter_by(name=name).one().id


def _lot_id(session, name: str) -> int:
    return session.query(Lot).filter_by(name=name).one().id


def _giulia_home_id(session) -> int:
    return session.query(Property).filter(Property.citizen.has(email="giulia@example.com")).one().id


def _giulia_sheet_id(session) -> int:
    return (
        session.query(EnergySheet)
        .filter(EnergySheet.citizen.has(email="giulia@example.com"))
        .one()
        .id
    )


def _cicciano_solare(session) -> int:
    return _campaign_id(session, "Cicciano Solare")


def _battipaglia_sole(session) -> int:
    return _campaign_id(session, "Battipaglia Sole")


def _lotto_2(session) -> int:
    return _lot_id(session, "Lotto 2")


def _lot_in_battipaglia(session) -> int:
    """Add a lot to "Battipaglia Sole" and return its id.

    Every lot of the seed is in Ottaviano (NA), inside the area of both installers, so the
    test adds one in the province of Salerno, outside the area "Napoli" of Fotovoltaica
    Vesuviana. Only this test's database changes, not the seed.
    """
    campaign = session.query(Campaign).filter_by(name="Battipaglia Sole").one()
    lot = Lot(
        name="Lotto Battipaglia",
        member_count=1,
        total_power_kwp=4.5,
        latitude=40.6086,
        longitude=14.9822,
        status=LotStatus.OPEN,
        offers_closing_date=datetime.date(2027, 2, 10),
        campaign=campaign,
        packages=list(campaign.packages),
    )
    session.add(lot)
    session.commit()
    return lot.id


# The property checks of RF_GCI_1 and RF_GCI_2 (`_own_property` in
# services/citizen/citizen_controller.py) raise a bare `ForbiddenError()`, so a property of
# another citizen gets the default message, the same as the role 403. The role test above
# already proves that a citizen passes the role check of these routes, so here the 403 can
# only come from the ownership check.
PROPERTY_NOT_OWNED_MESSAGE = FORBIDDEN_BODY["message"]


def _regione_campania(session) -> int:
    return session.query(Region).filter_by(name="Regione Campania").one().id


def _municipality_of_another_region(session) -> int:
    """Add "Regione Lazio" with the municipality "Anzio" and return the id of Anzio.

    Every municipality of the seed belongs to Regione Campania, so the test adds a second
    region with one municipality (RF_GR_1, issue #74). Only this test's database changes,
    not the seed.
    """
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(
            username="regione.lazio@example.com", password_hash="hash", role=Role.REGION
        ),
    )
    anzio = Municipality(
        name="Anzio",
        province="NA",
        email="comune.anzio@pec.it",
        region=lazio,
        credentials=Credentials(
            username="comune.anzio@pec.it", password_hash="hash", role=Role.MUNICIPALITY
        ),
    )
    session.add_all([lazio, anzio])
    session.commit()
    return anzio.id


# The routes of the admin on a region (RF_GA_2, issue #38) have no owner but the admin, who
# may change every region: the 403 a region gets on its own row comes from the role check,
# with the default message, as for the properties above.
REGION_NOT_OWNED_MESSAGE = FORBIDDEN_BODY["message"]

OWNERSHIP: dict[tuple[str, str], tuple[str, Callable, str]] = {
    ("GET", "/api/citizen/campaigns/<int:campaign_id>"): (
        "giulia@example.com",
        _battipaglia_sole,
        CAMPAIGN_NOT_AVAILABLE_MESSAGE,
    ),
    ("PUT", "/api/citizen/properties/<int:property_id>"): (
        "aderente27@example.com",
        _giulia_home_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("DELETE", "/api/citizen/properties/<int:property_id>"): (
        "aderente27@example.com",
        _giulia_home_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("PUT", "/api/citizen/properties/<int:property_id>/consumption"): (
        "aderente27@example.com",
        _giulia_home_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/citizen/properties/<int:property_id>/plant"): (
        "aderente27@example.com",
        _giulia_home_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/citizen/properties/<int:property_id>/energy-sheet/summary"): (
        "aderente27@example.com",
        _giulia_home_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("POST", "/api/citizen/properties/<int:property_id>/energy-sheet"): (
        "aderente27@example.com",
        _giulia_home_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/citizen/energy-sheets/<int:energy_sheet_id>"): (
        "aderente27@example.com",
        _giulia_sheet_id,
        PROPERTY_NOT_OWNED_MESSAGE,
    ),
    ("PUT", "/api/municipality/campaigns/<int:campaign_id>"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("POST", "/api/municipality/campaigns/<int:campaign_id>/cancellation"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/enrollments"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/map"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/statistics"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/municipality/campaigns/<int:campaign_id>/lots"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("POST", "/api/municipality/campaigns/<int:campaign_id>/lots"): (
        "comune.ottaviano@example.com",
        _cicciano_solare,
        CAMPAIGN_NOT_OWNED_MESSAGE,
    ),
    ("PUT", "/api/municipality/lots/<int:lot_id>"): (
        "comune.cicciano@example.com",
        _lotto_2,
        LOT_NOT_OWNED_MESSAGE,
    ),
    ("DELETE", "/api/municipality/lots/<int:lot_id>"): (
        "comune.cicciano@example.com",
        _lotto_2,
        LOT_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/installer/campaigns/<int:campaign_id>/lots"): (
        "vesuviana@example.com",
        _battipaglia_sole,
        CAMPAIGN_OUTSIDE_AREA_MESSAGE,
    ),
    ("GET", "/api/installer/lots/<int:lot_id>/offer"): (
        "vesuviana@example.com",
        _lot_in_battipaglia,
        LOT_OUTSIDE_AREA_MESSAGE,
    ),
    ("POST", "/api/installer/lots/<int:lot_id>/offer"): (
        "vesuviana@example.com",
        _lot_in_battipaglia,
        LOT_OUTSIDE_AREA_MESSAGE,
    ),
    ("PUT", "/api/installer/lots/<int:lot_id>/offer"): (
        "vesuviana@example.com",
        _lot_in_battipaglia,
        LOT_OUTSIDE_AREA_MESSAGE,
    ),
    ("DELETE", "/api/installer/lots/<int:lot_id>/offer"): (
        "vesuviana@example.com",
        _lot_in_battipaglia,
        LOT_OUTSIDE_AREA_MESSAGE,
    ),
    ("PUT", "/api/region/municipalities/<int:municipality_id>"): (
        "regione.campania@example.com",
        _municipality_of_another_region,
        MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    ),
    ("POST", "/api/region/municipalities/<int:municipality_id>/credentials"): (
        "regione.campania@example.com",
        _municipality_of_another_region,
        MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    ),
    ("POST", "/api/region/municipalities/<int:municipality_id>/disable"): (
        "regione.campania@example.com",
        _municipality_of_another_region,
        MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    ),
    ("POST", "/api/region/municipalities/<int:municipality_id>/enable"): (
        "regione.campania@example.com",
        _municipality_of_another_region,
        MUNICIPALITY_NOT_AVAILABLE_MESSAGE,
    ),
    ("PUT", "/api/admin/regions/<int:region_id>"): (
        "regione.campania@example.com",
        _regione_campania,
        REGION_NOT_OWNED_MESSAGE,
    ),
    ("POST", "/api/admin/regions/<int:region_id>/credentials"): (
        "regione.campania@example.com",
        _regione_campania,
        REGION_NOT_OWNED_MESSAGE,
    ),
    ("GET", "/api/assistant/sources/<int:content_id>"): (
        "comune.cicciano@example.com",
        lambda session: UNKNOWN_ID,
        FORBIDDEN_BODY["message"],
    ),
}
"""Every route with an id in the path: an account, a resolver of the id of a resource of
someone else in the seed data, and the message of the ownership 403 the account must get."""

_ARGUMENT = re.compile(r"<[^>]+>")


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def registered_routes(app) -> set[tuple[str, str]]:
    """Return `(method, rule)` of every route of `app`, without HEAD, OPTIONS and `static`."""
    return {
        (method, rule.rule)
        for rule in app.url_map.iter_rules()
        if rule.endpoint != "static"
        for method in rule.methods - {"HEAD", "OPTIONS"}
    }


def concrete_path(rule: str, value: int = UNKNOWN_ID) -> str:
    """Return `rule` with every `<…>` argument replaced by `value`."""
    return _ARGUMENT.sub(str(value), rule)


def call(client, method: str, path: str, token: str | None = None):
    """Call `path` with no body, with `token` as Bearer token when given."""
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return client.open(path, method=method, headers=headers)


def login(client, username: str) -> str:
    """Log in with a seed account and return its token."""
    response = client.post(
        "/api/user/login", json={"username": username, "password": SEED_PASSWORD}
    )
    assert response.status_code == 200, f"login of {username}: {response.get_json()}"
    return response.get_json()["token"]


def is_role_denied(response) -> bool:
    """Tell whether `response` is the 403 of `@role_required` for another role."""
    body = response.get_json(silent=True)
    return response.status_code == 403 and body == {"error": FORBIDDEN_BODY}


def is_allowed(response) -> bool:
    """Tell whether the request got past the role check: not 401, not the role 403, no 5xx."""
    return (
        response.status_code != 401 and not is_role_denied(response) and response.status_code < 500
    )


def _describe(response) -> str:
    return f"{response.status_code} {response.get_json(silent=True)}"


def _route_id(route: tuple[str, str]) -> str:
    return f"{route[0]} {route[1]}"


def test_rnf_af_2_every_route_is_in_the_table(app):
    registered = registered_routes(app)
    missing = sorted(registered - set(ROUTES))
    stale = sorted(set(ROUTES) - registered)
    lines = "\n".join(f'    ("{method}", "{rule}"): TODO_ROLES,' for method, rule in missing)
    assert not missing and not stale, (
        f"Routes missing from ROUTES (add them with their roles):\n{lines}\n"
        f"Rows of ROUTES that are not routes any more: {stale}"
    )


def test_rnf_af_2_public_routes_are_the_documented_ones():
    public = {route for route, allowed in ROUTES.items() if allowed == PUBLIC}
    assert public == PUBLIC_ROUTES


@pytest.mark.parametrize("route", sorted(ROUTES), ids=_route_id)
def test_rnf_af_2_role_check_of_each_route(client, seeded, route):
    method, rule = route
    allowed = ROUTES[route]
    path = concrete_path(rule)

    if allowed == PUBLIC:
        response = call(client, method, path)
        assert is_allowed(response), f"{method} {path} with no token: {_describe(response)}"
        return

    for token in (None, "not-a-token"):
        response = call(client, method, path, token)
        caller = "no token" if token is None else "an invalid token"
        assert response.status_code == 401, f"{method} {path} with {caller}: {_describe(response)}"
        assert response.get_json()["error"]["code"] == "UNAUTHORIZED"

    for role, username in ACCOUNTS.items():
        # A new token for each call: POST /api/user/logout ends the token it gets.
        response = call(client, method, path, login(client, username))
        if role in allowed:
            assert is_allowed(response), (
                f"{method} {path} as {role.name} ({username}) should pass: {_describe(response)}"
            )
        else:
            assert is_role_denied(response), (
                f"{method} {path} as {role.name} ({username}) should get the role 403: "
                f"{_describe(response)}"
            )


def test_rnf_af_2_every_id_route_has_an_ownership_row():
    id_routes = {route for route in ROUTES if _ARGUMENT.search(route[1])}
    missing = sorted(id_routes - set(OWNERSHIP))
    stale = sorted(set(OWNERSHIP) - id_routes)
    lines = "\n".join(
        f'    ("{method}", "{rule}"): ("<account>", <resolver of an id of someone else>, '
        f'"<message of the ownership 403>"),'
        for method, rule in missing
    )
    assert not missing and not stale, (
        f"Routes with an id missing from OWNERSHIP (add an account, the resolver of an id "
        f"of a resource of someone else in the seed data, and the expected message):\n"
        f"{lines}\n"
        f"Rows of OWNERSHIP to remove (no route with an id any more): {stale}"
    )


@pytest.mark.parametrize("route", sorted(OWNERSHIP), ids=_route_id)
def test_rnf_af_2_resource_of_another_owner_gives_403(client, seeded, route):
    method, rule = route
    username, resolve, message = OWNERSHIP[route]
    path = concrete_path(rule, resolve(seeded.session))

    response = call(client, method, path, login(client, username))

    assert response.status_code == 403, f"{method} {path} as {username}: {_describe(response)}"
    assert response.get_json() == {
        "error": {"code": "FORBIDDEN", "message": message, "fields": []}
    }, f"{method} {path} as {username}: {_describe(response)}"
