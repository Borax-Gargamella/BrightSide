"""Issue #45: CampaignLotViewService (UC_GI_1) on the seed data (SQLite).

One test per frame of `docs/spec/test/cp_UC_GI_1.md` (test plan C10_TP 9.2), then the
limits of the filter, the operating area and the lots. The date of today is fixed at
2 December 2026, as in the precondition of the test plan.
"""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from errors import (
    DatabaseConnectionError,
    ForbiddenError,
    InvalidDataError,
    UnauthorizedError,
)
from models import (
    Campaign,
    CampaignStatus,
    Credentials,
    Enrollment,
    EnrollmentStatus,
    Installer,
    Lot,
    Municipality,
    Package,
    Region,
    Role,
)
from seed import seed_database
from services.installer.campaign_lot_view_service import (
    CAMPAIGN_NOT_OPEN_MESSAGE,
    CAMPAIGN_OUTSIDE_AREA_MESSAGE,
    INVALID_FILTER_MESSAGE,
    OUTSIDE_AREA_MESSAGE,
    PROVINCES,
)
from services.installer.campania_municipalities import MUNICIPALITIES
from services.installer.installer_controller import InstallerController

TODAY = datetime.date(2026, 12, 2)
DATABASE_MESSAGE = "Impossibile connettersi al database, riprovare più tardi"


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def service_on(today=TODAY):
    return InstallerController.default(lambda: today).campaign_lot_view_service


@pytest.fixture
def service(seeded):
    return service_on()


def installer(company_name):
    return Installer.query.filter_by(company_name=company_name).one()


@pytest.fixture
def vesuviana(seeded):
    """The installer of the test plan: operating area "Napoli"."""
    return installer("Fotovoltaica Vesuviana S.r.l.").id


@pytest.fixture
def solesud(seeded):
    """Operating area "Campania": every province of the region."""
    return installer("SoleSud S.r.l.").id


def campaign_id(name):
    return Campaign.query.filter_by(name=name).one().id


def rows(database):
    """Number of rows of the tables UC_GI_1 reads: they must not change."""
    tables = (Campaign, Lot, Enrollment, Installer, Municipality, Credentials)
    return {
        table: database.session.scalar(select(func.count()).select_from(table)) for table in tables
    }


def names(campaigns):
    return [campaign["name"] for campaign in campaigns]


# --- Test frames of cp_UC_GI_1 -------------------------------------------------------


def test_tc_gi_1_1_filter_matching_no_territory(seeded, service, vesuviana):
    before = rows(seeded)

    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, "Napolii")

    assert caught.value.status == 400
    assert caught.value.fields == ["geo_filter"]
    assert caught.value.message == INVALID_FILTER_MESSAGE.format("Napolii")
    assert caught.value.message == (
        "Filtro non valido: «Napolii» non è una Provincia o un Comune della Campania. "
        "Modificare o rimuovere il filtro."
    )
    assert rows(seeded) == before


def test_tc_gi_1_2_filter_outside_the_operating_area(seeded, service, vesuviana):
    before = rows(seeded)

    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, "Salerno")

    assert caught.value.status == 400
    assert caught.value.fields == ["geo_filter"]
    assert caught.value.message == (
        "Il territorio «Salerno» è esterno alla tua area operativa (Provincia di Napoli). "
        "Modificare o rimuovere il filtro."
    )
    assert rows(seeded) == before


def test_tc_gi_1_3_no_open_campaign_for_the_filter(seeded, service, vesuviana):
    before = rows(seeded)
    nola = Campaign.query.filter_by(name="Nola Energia 2027").one()
    assert nola.status is CampaignStatus.SCHEDULED

    assert service.search_campaigns(vesuviana, "Nola") == []
    assert rows(seeded) == before


def test_tc_gi_1_4_database_unreachable(seeded, service, vesuviana):
    before = rows(seeded)
    unreachable = OperationalError("SELECT", {}, Exception("connection refused"))

    with (
        patch.object(seeded.session, "get", side_effect=unreachable),
        patch.object(seeded.session, "scalar", side_effect=unreachable),
        patch.object(seeded.session, "scalars", side_effect=unreachable),
        patch.object(seeded.session, "execute", side_effect=unreachable),
        patch.object(seeded.session, "rollback", side_effect=unreachable),
        pytest.raises(DatabaseConnectionError) as caught,
    ):
        service.search_campaigns(vesuviana, "Ottaviano")

    assert caught.value.status == 503
    assert caught.value.message == DATABASE_MESSAGE
    assert rows(seeded) == before


def test_tc_gi_1_5_valid_filter_lists_the_open_campaigns_of_the_municipality(
    seeded, service, vesuviana
):
    before = rows(seeded)

    campaigns = service.search_campaigns(vesuviana, "Ottaviano")

    assert campaigns == [
        {
            "id": campaign_id("Ottaviano Solare 2027"),
            "name": "Ottaviano Solare 2027",
            "municipality": "Ottaviano",
            "province": "NA",
            # The precondition says 28 February 2027: the seed keeps its date (cp_UC_GI_1).
            "closing_date": "2027-03-31",
            "status": "OPEN",
            "lot_count": 3,
        }
    ]
    assert rows(seeded) == before


def test_tc_gi_1_6_no_filter_lists_the_open_campaigns_of_the_area(seeded, service, vesuviana):
    before = rows(seeded)

    campaigns = service.search_campaigns(vesuviana, "")

    assert names(campaigns) == ["Cicciano Solare", "Ottaviano Solare 2027"]
    assert {campaign["name"]: campaign["lot_count"] for campaign in campaigns} == {
        "Cicciano Solare": 0,
        "Ottaviano Solare 2027": 3,
    }
    assert rows(seeded) == before


def test_tc_gi_1_7_campaign_without_lots(seeded, service, vesuviana):
    before = rows(seeded)
    cicciano = service.search_campaigns(vesuviana, "")[0]

    result = service.get_campaign_lots(vesuviana, cicciano["id"])

    assert result["campaign"]["name"] == "Cicciano Solare"
    assert result["lots"] == []
    assert rows(seeded) == before


def test_tc_gi_1_8_lots_need_no_call_to_the_map_service(seeded, service, vesuviana):
    # The positions are the coordinates saved in the database (SDD 3.3): even with the
    # map service down, the lots come back; the web app shows the message of 4.b1 on its
    # map (`'TC_GI_1_8 ...'` in src/webapp/test/installer/).
    before = rows(seeded)
    ottaviano = service.search_campaigns(vesuviana, "Ottaviano")[0]

    with patch(
        "external.map_service_client.MapServiceClient.geocode",
        side_effect=AssertionError("the map service must not be called"),
    ) as geocode:
        result = service.get_campaign_lots(vesuviana, ottaviano["id"])

    geocode.assert_not_called()
    assert [(lot["latitude"], lot["longitude"]) for lot in result["lots"]] == [
        (40.8497, 14.4785),
        (40.8556, 14.4870),
        (40.8440, 14.4690),
    ]
    assert rows(seeded) == before


def test_tc_gi_1_9_lots_with_members_power_packages_and_position(seeded, service, vesuviana):
    before = rows(seeded)
    ottaviano = service.search_campaigns(vesuviana, "Ottaviano")[0]

    result = service.get_campaign_lots(vesuviana, ottaviano["id"])

    assert result["campaign"] == {
        "id": ottaviano["id"],
        "name": "Ottaviano Solare 2027",
        "municipality": "Ottaviano",
        "province": "NA",
        "closing_date": "2027-03-31",
        "status": "OPEN",
    }
    assert [lot["name"] for lot in result["lots"]] == ["Lotto 1", "Lotto 2", "Lotto 3"]
    lot_2 = result["lots"][1]
    assert lot_2 == {
        "id": Lot.query.filter_by(name="Lotto 2").one().id,
        "name": "Lotto 2",
        "member_count": 12,
        "total_power_kwp": 54.0,
        "latitude": 40.8556,
        "longitude": 14.4870,
        "status": "OPEN",
        "offers_closing_date": "2027-03-20",
        "packages": [
            {"name": "Solo impianto", "count": 5},
            {"name": "Impianto + batteria", "count": 7},
        ],
    }
    assert result["lots"][0]["packages"] == [{"name": "Solo impianto", "count": 8}]
    assert result["lots"][2]["status"] == "CLOSED"
    assert rows(seeded) == before


# --- Issue #45: acceptance criteria and limits -----------------------------------------


def test_rf_gi_1_cicciano_is_seen_by_solesud_and_vesuviana_not_by_salerno(
    seeded, service, solesud, vesuviana
):
    campania = Region.query.one()
    salerno = Installer(
        company_name="Sole Salerno S.r.l.",
        vat_number="11122233344",
        certified_email="sole.salerno@pec.it",
        contact_person="Marco",
        operating_area="Salerno",
        region=campania,
        credentials=Credentials(
            username="sole.salerno@pec.it", password_hash="h", role=Role.INSTALLER
        ),
    )
    seeded.session.add(salerno)
    seeded.session.commit()

    assert "Cicciano Solare" in names(service.search_campaigns(solesud, None))
    assert "Cicciano Solare" in names(service.search_campaigns(vesuviana, None))
    assert names(service.search_campaigns(salerno.id, None)) == ["Battipaglia Sole"]


def test_rf_gi_1_the_whole_region_for_an_area_of_campania(service, solesud):
    assert names(service.search_campaigns(solesud, "")) == [
        "Cicciano Solare",
        "Battipaglia Sole",
        "Ottaviano Solare 2027",
    ]
    assert names(service.search_campaigns(solesud, "Salerno")) == ["Battipaglia Sole"]
    assert names(service.search_campaigns(solesud, "Regione Campania")) == names(
        service.search_campaigns(solesud, None)
    )


@pytest.mark.parametrize(
    "geo_filter",
    ["Napoli", "napoli", "  Provincia   di   NAPOLI ", "provincia di napoli"],
)
def test_rf_gi_1_a_province_in_any_case_and_with_its_prefix(service, vesuviana, geo_filter):
    assert names(service.search_campaigns(vesuviana, geo_filter)) == [
        "Cicciano Solare",
        "Ottaviano Solare 2027",
    ]


@pytest.mark.parametrize("geo_filter", ["  ottaviano ", "OTTAVIANO"])
def test_rf_gi_1_a_municipality_ignores_case_and_spaces(service, vesuviana, geo_filter):
    assert names(service.search_campaigns(vesuviana, geo_filter)) == ["Ottaviano Solare 2027"]


@pytest.mark.parametrize("geo_filter", [None, "", "   ", 42])
def test_rf_gi_1_no_filter_is_the_whole_area(service, vesuviana, geo_filter):
    assert len(service.search_campaigns(vesuviana, geo_filter)) == 2


@pytest.mark.parametrize("geo_filter", ["Campania", "Battipaglia", "Provincia di Avellino"])
def test_rf_gi_1_territories_outside_the_province_of_napoli(service, vesuviana, geo_filter):
    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, geo_filter)

    assert caught.value.message == OUTSIDE_AREA_MESSAGE.format(geo_filter, "Provincia di Napoli")


@pytest.mark.parametrize("geo_filter", ["Milano", "Provincia di Ottaviano", "Vesuvio", "%"])
def test_rf_gi_1_names_that_are_no_territory_of_the_region(service, vesuviana, geo_filter):
    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, geo_filter)

    assert caught.value.message == INVALID_FILTER_MESSAGE.format(geo_filter)
    assert caught.value.fields == ["geo_filter"]


def test_rf_gi_1_a_municipality_of_another_region_is_no_territory(seeded, service, vesuviana):
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(username="lazio@example.com", password_hash="h", role=Role.REGION),
    )
    seeded.session.add(
        Municipality(
            name="Roma",
            province="RM",
            email="comune.roma@example.com",
            region=lazio,
            credentials=Credentials(
                username="roma@example.com", password_hash="h", role=Role.MUNICIPALITY
            ),
        )
    )
    seeded.session.commit()

    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, "Roma")

    assert caught.value.message == INVALID_FILTER_MESSAGE.format("Roma")


def test_rf_gi_1_a_very_long_filter_is_cut_in_the_message(service, vesuviana):
    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, "x" * 101)

    assert caught.value.message == INVALID_FILTER_MESSAGE.format("x" * 100 + "…")


def test_rf_gi_1_the_statuses_are_updated_before_the_list(seeded, vesuviana):
    # 5 March 2027: Cicciano Solare closed on 31 January, Nola Energia 2027 opened on 1 March.
    service = service_on(datetime.date(2027, 3, 5))

    assert names(service.search_campaigns(vesuviana, "")) == [
        "Nola Energia 2027",
        "Ottaviano Solare 2027",
    ]
    seeded.session.expire_all()
    assert Campaign.query.filter_by(name="Cicciano Solare").one().status is CampaignStatus.CLOSED


def test_rf_gi_1_an_unknown_operating_area_sees_nothing(seeded, service, vesuviana):
    seeded.session.get(Installer, vesuviana).operating_area = "Lombardia"
    seeded.session.commit()

    assert service.search_campaigns(vesuviana, None) == []
    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, "Napoli")
    assert caught.value.message == OUTSIDE_AREA_MESSAGE.format("Napoli", "Lombardia")
    with pytest.raises(ForbiddenError):
        service.get_campaign_lots(vesuviana, campaign_id("Ottaviano Solare 2027"))


def test_rf_gi_1_area_labels(seeded, service, solesud):
    seeded.session.get(Installer, solesud).operating_area = "Avellino"

    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(solesud, "Napoli")

    assert caught.value.message == OUTSIDE_AREA_MESSAGE.format("Napoli", "Provincia di Avellino")
    assert set(PROVINCES) == {"Avellino", "Benevento", "Caserta", "Napoli", "Salerno"}


def test_rf_gi_1_area_label_of_the_region(seeded, service, vesuviana):
    seeded.session.get(Installer, vesuviana).operating_area = "Campania"

    assert names(service.search_campaigns(vesuviana, "Provincia di Napoli")) == [
        "Cicciano Solare",
        "Ottaviano Solare 2027",
    ]
    assert names(service.search_campaigns(vesuviana, "Battipaglia")) == ["Battipaglia Sole"]


def test_rf_gi_1_unknown_installer_is_unauthorized(service, seeded):
    with pytest.raises(UnauthorizedError):
        service.search_campaigns(9999, None)
    with pytest.raises(UnauthorizedError):
        service.get_campaign_lots(9999, campaign_id("Cicciano Solare"))


def test_rf_gi_1_lots_outside_the_area_are_forbidden(seeded, service, vesuviana):
    before = rows(seeded)

    with pytest.raises(ForbiddenError) as caught:
        service.get_campaign_lots(vesuviana, campaign_id("Battipaglia Sole"))

    assert caught.value.status == 403
    assert caught.value.message == CAMPAIGN_OUTSIDE_AREA_MESSAGE
    assert CAMPAIGN_OUTSIDE_AREA_MESSAGE == "Campagna non disponibile nella tua area operativa"
    assert rows(seeded) == before


def test_rf_gi_1_lots_of_no_campaign_are_forbidden(service, vesuviana):
    with pytest.raises(ForbiddenError):
        service.get_campaign_lots(vesuviana, 9999)


def test_rf_gi_1_lots_of_a_province_of_another_region_are_forbidden(seeded, service, solesud):
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(username="lazio@example.com", password_hash="h", role=Role.REGION),
    )
    # Same province code as a province of Campania, in another region.
    caserta_bis = Municipality(
        name="Altrove",
        province="CE",
        email="comune.altrove@example.com",
        region=lazio,
        credentials=Credentials(
            username="altrove@example.com", password_hash="h", role=Role.MUNICIPALITY
        ),
    )
    campaign = Campaign(
        name="Altrove Solare",
        opening_date=datetime.date(2026, 11, 1),
        closing_date=datetime.date(2027, 1, 31),
        min_enrollments=10,
        status=CampaignStatus.OPEN,
        municipality=caserta_bis,
    )
    seeded.session.add(campaign)
    seeded.session.commit()

    with pytest.raises(ForbiddenError):
        service.get_campaign_lots(solesud, campaign.id)


def test_rf_gi_1_lots_of_a_closed_campaign_of_the_area_are_shown(seeded, service, vesuviana):
    # The campaign may close while the installer reads its list (SCD_GCO_1).
    Campaign.query.filter_by(name="Ottaviano Solare 2027").one().status = CampaignStatus.CLOSED
    seeded.session.commit()

    result = service.get_campaign_lots(vesuviana, campaign_id("Ottaviano Solare 2027"))

    assert result["campaign"]["status"] == "CLOSED"
    assert len(result["lots"]) == 3


def test_rf_gi_1_packages_count_only_active_enrollments_and_keep_every_package(
    seeded, service, vesuviana
):
    lot_1 = Lot.query.filter_by(name="Lotto 1").one()
    battery = Package.query.filter_by(name="Impianto + batteria").one()
    enrollments = Enrollment.query.filter_by(lot_id=lot_1.id).order_by(Enrollment.id).all()
    enrollments[0].status = EnrollmentStatus.WITHDRAWN
    enrollments[1].package = battery  # a package that is not among those of the lot
    seeded.session.commit()

    result = service.get_campaign_lots(vesuviana, campaign_id("Ottaviano Solare 2027"))

    assert result["lots"][0]["packages"] == [
        {"name": "Solo impianto", "count": 6},
        {"name": "Impianto + batteria", "count": 1},
    ]


def test_rf_gi_1_a_package_without_enrollments_counts_zero(seeded, service, vesuviana):
    for enrollment in Enrollment.query.filter(Enrollment.lot_id.isnot(None)):
        seeded.session.delete(enrollment)
    seeded.session.commit()

    result = service.get_campaign_lots(vesuviana, campaign_id("Ottaviano Solare 2027"))

    assert result["lots"][1]["packages"] == [
        {"name": "Solo impianto", "count": 0},
        {"name": "Impianto + batteria", "count": 0},
    ]


def test_rf_gi_1_database_lost_while_reading_the_lots(seeded, service, vesuviana):
    ottaviano = campaign_id("Ottaviano Solare 2027")
    lost = OperationalError("SELECT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "execute", side_effect=lost),
        pytest.raises(DatabaseConnectionError) as caught,
    ):
        service.get_campaign_lots(vesuviana, ottaviano)

    assert caught.value.message == DATABASE_MESSAGE


def test_rf_gi_1_database_lost_after_the_installer_was_read(seeded, service, vesuviana):
    lost = OperationalError("SELECT", {}, Exception("connection lost"))

    with (
        patch.object(seeded.session, "scalars", side_effect=lost),
        pytest.raises(DatabaseConnectionError),
    ):
        service.search_campaigns(vesuviana, None)


# --- Issue #45 review: every municipality of Campania, and the operating area ----------


@pytest.mark.parametrize("geo_filter", ["Saviano", "Pompei", "Pomigliano d'Arco", "Nola"])
def test_rf_gi_1_a_municipality_not_in_brightside_is_a_valid_filter(
    seeded, service, vesuviana, geo_filter
):
    # Saviano has no account in BrightSide: it is a municipality of the province of
    # Napoli, so the filter is valid and finds no open campaign (flow 2.a1).
    assert Municipality.query.filter_by(name="Saviano").count() == 0

    assert service.search_campaigns(vesuviana, geo_filter) == []


@pytest.mark.parametrize(
    "geo_filter",
    ["SANTA MARIA LA CARITA", "santa maria la carità", "Pomigliano d’Arco", " saviano "],
)
def test_rf_gi_1_municipalities_ignore_case_accents_and_apostrophes(service, vesuviana, geo_filter):
    assert service.search_campaigns(vesuviana, geo_filter) == []


@pytest.mark.parametrize("geo_filter", ["Amalfi", "Caserta", "Benevento", "Ariano Irpino"])
def test_rf_gi_1_a_municipality_of_another_province_is_outside_the_area(
    service, vesuviana, geo_filter
):
    with pytest.raises(InvalidDataError) as caught:
        service.search_campaigns(vesuviana, geo_filter)

    assert caught.value.message == OUTSIDE_AREA_MESSAGE.format(geo_filter, "Provincia di Napoli")


def test_rf_gi_1_the_istat_list_has_every_municipality_of_campania():
    assert len(MUNICIPALITIES) == 550
    codes = list(MUNICIPALITIES.values())
    assert {code: codes.count(code) for code in PROVINCES.values()} == {
        "AV": 118,
        "BN": 78,
        "CE": 104,
        "NA": 92,
        "SA": 158,
    }
    for name in ("Cicciano", "Ottaviano", "Nola", "Saviano"):
        assert MUNICIPALITIES[name] == "NA"
    assert MUNICIPALITIES["Battipaglia"] == "SA"


def test_rf_gi_1_operating_area_of_the_installer(service, vesuviana, solesud):
    assert service.get_operating_area(vesuviana) == {
        "company_name": "Fotovoltaica Vesuviana S.r.l.",
        "operating_area": "Napoli",
    }
    assert service.get_operating_area(solesud)["operating_area"] == "Campania"
    with pytest.raises(UnauthorizedError):
        service.get_operating_area(9999)


# --- Issue #45 code review ------------------------------------------------------------


def open_campaign(database, municipality_name, province, region, campaign_name):
    """Add a municipality of [region] with an open campaign, and return the campaign."""
    username = f"comune{database.session.query(Municipality).count()}@example.com"
    campaign = Campaign(
        name=campaign_name,
        opening_date=datetime.date(2026, 11, 1),
        closing_date=datetime.date(2027, 1, 31),
        min_enrollments=10,
        status=CampaignStatus.OPEN,
        municipality=Municipality(
            name=municipality_name,
            province=province,
            email=username,
            region=region,
            credentials=Credentials(username=username, password_hash="h", role=Role.MUNICIPALITY),
        ),
    )
    database.session.add(campaign)
    database.session.commit()
    return campaign


def test_rf_gi_1_the_list_leaves_out_other_regions_like_the_lots(seeded, service, solesud):
    lazio = Region(
        name="Regione Lazio",
        email="regione.lazio@example.com",
        credentials=Credentials(username="lazio@example.com", password_hash="h", role=Role.REGION),
    )
    # Same province code as Caserta, in another region.
    other = open_campaign(seeded, "Altrove", "CE", lazio, "Altrove Solare")

    assert "Altrove Solare" not in names(service.search_campaigns(solesud, None))
    assert "Altrove Solare" not in names(service.search_campaigns(solesud, "Caserta"))
    with pytest.raises(ForbiddenError):
        service.get_campaign_lots(solesud, other.id)


@pytest.mark.parametrize(
    ("saved", "typed"),
    [
        ("Pomigliano d’Arco", "Pomigliano d'Arco"),
        ("Pomigliano d'Arco", "pomigliano d’arco"),
        ("Santa Maria la Carita", "Santa Maria la Carità"),
        ("SANTA MARIA LA CARITÀ", "santa maria la carita"),
        # Repeated spaces in the saved name (PR #63 review).
        ("Santa  Maria   la Carità ", "Santa Maria la Carità"),
        ("Pomigliano\td'Arco", "Pomigliano d'Arco"),
    ],
)
def test_rf_gi_1_a_name_saved_with_other_accents_or_apostrophes_is_found(
    seeded, service, vesuviana, saved, typed
):
    open_campaign(seeded, saved, "NA", Region.query.one(), "Campagna di prova")

    assert names(service.search_campaigns(vesuviana, typed)) == ["Campagna di prova"]


@pytest.mark.parametrize("status", [CampaignStatus.SCHEDULED, CampaignStatus.CANCELLED])
def test_rf_gi_1_lots_of_a_scheduled_or_cancelled_campaign_are_forbidden(
    seeded, service, vesuviana, status
):
    campaign = Campaign.query.filter_by(name="Ottaviano Solare 2027").one()
    campaign.status = status
    if status is CampaignStatus.SCHEDULED:
        campaign.opening_date = datetime.date(2027, 1, 10)
    seeded.session.commit()

    with pytest.raises(ForbiddenError) as caught:
        service.get_campaign_lots(vesuviana, campaign.id)

    assert caught.value.message == CAMPAIGN_NOT_OPEN_MESSAGE


def test_rf_gi_1_nola_scheduled_has_no_lots_page(seeded, service, vesuviana):
    with pytest.raises(ForbiddenError) as caught:
        service.get_campaign_lots(vesuviana, campaign_id("Nola Energia 2027"))

    assert caught.value.message == CAMPAIGN_NOT_OPEN_MESSAGE


def test_rf_gi_1_the_lots_page_updates_the_statuses_first(seeded, vesuviana):
    # 5 March 2027: Nola Energia 2027 opened on 1 March, Cicciano Solare closed on 31 January.
    service = service_on(datetime.date(2027, 3, 5))

    nola = service.get_campaign_lots(vesuviana, campaign_id("Nola Energia 2027"))
    cicciano = service.get_campaign_lots(vesuviana, campaign_id("Cicciano Solare"))

    assert nola["campaign"]["status"] == "OPEN"
    assert cicciano["campaign"]["status"] == "CLOSED"
