from werkzeug.security import check_password_hash

from extensions import db
from models import (
    Answer,
    Campaign,
    CampaignStatus,
    Citizen,
    Conversation,
    Credentials,
    EnergySheet,
    Enrollment,
    Installer,
    IseeBand,
    KnowledgeBaseContent,
    Lot,
    LotStatus,
    Municipality,
    Offer,
    OfficeContact,
    Package,
    Property,
    Question,
    Region,
    Role,
    StaticFaq,
    answer_content,
    campaign_package,
    lot_package,
)
from seed import SEED_PASSWORD, seed_database

EXPECTED_ROWS = {
    Credentials: 35,
    Region: 1,
    Municipality: 4,
    Installer: 2,
    Citizen: 27,
    Package: 2,
    Campaign: 4,
    Lot: 3,
    Offer: 1,
    Property: 1,
    EnergySheet: 1,
    Enrollment: 27,
    OfficeContact: 2,
    StaticFaq: 2,
    KnowledgeBaseContent: 1,
    Conversation: 0,
    Question: 0,
    Answer: 0,
}
EXPECTED_ASSOCIATION_ROWS = {campaign_package: 7, lot_package: 5, answer_content: 0}


def _count_rows():
    counts = {model: db.session.query(model).count() for model in EXPECTED_ROWS}
    for table in EXPECTED_ASSOCIATION_ROWS:
        counts[table] = db.session.execute(db.select(db.func.count()).select_from(table)).scalar()
    return counts


def test_seed_loads_the_expected_rows_in_every_table(database):
    seed_database()

    assert _count_rows() == {**EXPECTED_ROWS, **EXPECTED_ASSOCIATION_ROWS}


def test_seed_run_twice_gives_the_same_data(database):
    seed_database()
    first = _count_rows()
    seed_database()

    assert _count_rows() == first
    assert database.session.query(Campaign).filter_by(name="Cicciano Solare").count() == 1


def test_seed_has_one_account_per_role_with_a_hashed_password(database):
    seed_database()

    roles = {credentials.role for credentials in database.session.query(Credentials)}
    assert roles == set(Role)
    for credentials in database.session.query(Credentials):
        assert credentials.password_hash != SEED_PASSWORD
        assert check_password_hash(credentials.password_hash, SEED_PASSWORD)


def test_seed_contains_the_rad_scenarios(database):
    seed_database()

    cicciano = database.session.query(Campaign).filter_by(name="Cicciano Solare").one()
    assert cicciano.min_enrollments == 50
    assert cicciano.status is CampaignStatus.OPEN
    assert {p.name for p in cicciano.packages} == {"Solo impianto", "Impianto + batteria"}
    lot = database.session.query(Lot).filter_by(name="Lotto 2").one()
    assert (lot.member_count, lot.total_power_kwp) == (12, 54.0)
    assert lot.campaign.name == "Ottaviano Solare 2027"
    giulia = database.session.query(Citizen).filter_by(email="giulia@example.com").one()
    assert database.session.query(Property).one().annual_consumption == 3200.0
    assert giulia.isee_band is IseeBand.LOWER_MIDDLE


def test_seed_cli_command_loads_the_data(app, database):
    result = app.test_cli_runner().invoke(args=["seed"])

    assert result.exit_code == 0, result.output
    assert database.session.query(Credentials).count() == EXPECTED_ROWS[Credentials]


def test_rf_gci_1_seed_home_of_giulia_is_in_cicciano(database):
    seed_database()

    home = (
        database.session.query(Property).filter_by(address="Via Roma 10, 80033 Cicciano (NA)").one()
    )
    assert home.municipality.name == "Cicciano"


def test_rf_gi_1_seed_has_the_campaigns_and_lots_of_the_test_plan(database):
    seed_database()

    def campaign(name):
        return database.session.query(Campaign).filter_by(name=name).one()

    ottaviano = campaign("Ottaviano Solare 2027")
    assert [lot.name for lot in ottaviano.lots] == ["Lotto 1", "Lotto 2", "Lotto 3"]
    lot_3 = ottaviano.lots[2]
    assert lot_3.status is LotStatus.CLOSED
    assert campaign("Cicciano Solare").lots == []
    nola = campaign("Nola Energia 2027")
    assert (nola.status, nola.municipality.province) == (CampaignStatus.SCHEDULED, "NA")
    battipaglia = campaign("Battipaglia Sole")
    assert (battipaglia.status, battipaglia.municipality.province) == (CampaignStatus.OPEN, "SA")


def test_rf_gi_1_seed_lot_members_match_their_enrollments(database):
    seed_database()

    for lot in database.session.query(Lot):
        enrollments = database.session.query(Enrollment).filter_by(lot_id=lot.id).all()
        assert len(enrollments) == lot.member_count
        assert {enrollment.campaign_id for enrollment in enrollments} == {lot.campaign_id}
        assert {enrollment.package for enrollment in enrollments} <= set(lot.packages)
    lot_2 = database.session.query(Lot).filter_by(name="Lotto 2").one()
    packages = [
        enrollment.package.name
        for enrollment in database.session.query(Enrollment).filter_by(lot_id=lot_2.id)
    ]
    assert (packages.count("Solo impianto"), packages.count("Impianto + batteria")) == (5, 7)
