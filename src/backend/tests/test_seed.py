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
    Credentials: 7,
    Region: 1,
    Municipality: 2,
    Installer: 2,
    Citizen: 1,
    Package: 2,
    Campaign: 2,
    Lot: 2,
    Offer: 1,
    Property: 1,
    EnergySheet: 1,
    Enrollment: 1,
    OfficeContact: 2,
    StaticFaq: 2,
    KnowledgeBaseContent: 1,
    Conversation: 0,
    Question: 0,
    Answer: 0,
}
EXPECTED_ASSOCIATION_ROWS = {campaign_package: 4, lot_package: 3, answer_content: 0}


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
    giulia = database.session.query(Citizen).one()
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
