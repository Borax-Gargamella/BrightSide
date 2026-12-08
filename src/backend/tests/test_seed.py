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
    EnrollmentStatus,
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
from seed import SEED_PASSWORD, load_office_contacts, load_static_faqs, seed_database

EXPECTED_ROWS = {
    Credentials: 44,
    Region: 1,
    Municipality: 4,
    Installer: 2,
    Citizen: 36,
    Package: 2,
    Campaign: 4,
    Lot: 3,
    Offer: 1,
    Property: 10,
    EnergySheet: 10,
    Enrollment: 36,
    OfficeContact: 3,
    StaticFaq: 14,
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
    home = database.session.query(Property).filter_by(citizen_id=giulia.id).one()
    assert home.annual_consumption == 3200.0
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


def _free_cicciano_enrollments(database):
    campaign = database.session.query(Campaign).filter_by(name="Cicciano Solare").one()
    giulia = database.session.query(Citizen).filter_by(email="giulia@example.com").one()
    return (
        database.session.query(Enrollment)
        .filter(Enrollment.campaign_id == campaign.id, Enrollment.citizen_id != giulia.id)
        .all()
    )


def test_rf_gco_6_seed_has_nine_free_enrollments_in_cicciano(database):
    seed_database()

    enrollments = _free_cicciano_enrollments(database)

    assert len(enrollments) == 9
    assert {enrollment.status for enrollment in enrollments} == {EnrollmentStatus.ACTIVE}
    assert {enrollment.lot_id for enrollment in enrollments} == {None}
    assert len({enrollment.citizen_id for enrollment in enrollments}) == 9
    packages = [enrollment.package.name for enrollment in enrollments]
    assert (packages.count("Solo impianto"), packages.count("Impianto + batteria")) == (5, 4)


def test_rf_gco_6_seed_free_enrollments_have_sheets_and_coordinates(database):
    seed_database()

    for enrollment in _free_cicciano_enrollments(database):
        sheet = enrollment.energy_sheet
        assert sheet is not None
        assert 2.5 <= sheet.system_size <= 6.0
        assert sheet.citizen_id == enrollment.citizen_id
        home = sheet.property
        assert home.citizen_id == enrollment.citizen_id
        assert home.municipality.name == "Cicciano"
        assert abs(home.latitude - 40.96) < 0.02
        assert abs(home.longitude - 14.54) < 0.02


def test_rf_gco_6_seed_free_citizens_have_example_accounts(database):
    seed_database()

    for enrollment in _free_cicciano_enrollments(database):
        citizen = enrollment.citizen
        assert citizen.email.endswith("@example.com")
        assert citizen.credentials.username == citizen.email
        assert citizen.credentials.role is Role.CITIZEN
        assert citizen.isee_band is None


def test_seed_loads_static_faqs_from_yaml(database):
    seed_database()

    faqs = database.session.query(StaticFaq).order_by(StaticFaq.id).all()

    assert len(faqs) == 14
    assert faqs[0].question == "Che cos'è BrightSide?"
    assert faqs[0].answer.startswith("BrightSide è la piattaforma pubblica")


def test_seed_office_name_includes_the_authority(database):
    seed_database()

    contacts = database.session.query(OfficeContact).order_by(OfficeContact.id).all()

    assert len(contacts) == 3
    assert contacts[0].office == "Comune di Cicciano – Ufficio Affari Generali"
    assert contacts[0].email == "affarigenerali@comune.cicciano.na.it"
    assert contacts[0].phone == "+39 081 3150447"
    for contact in contacts:
        values = (contact.office, contact.email, contact.phone)
        assert not any("pec" in value.lower() for value in values)


def test_load_functions_read_a_given_file(tmp_path):
    faq_file = tmp_path / "faq.yaml"
    faq_file.write_text(
        "- domanda: Domanda di prova? \n  risposta: Risposta di prova. \n", encoding="utf-8"
    )
    contact_file = tmp_path / "contatti.yaml"
    contact_file.write_text(
        "- ente: Comune di Prova\n"
        "  ufficio: Ufficio di Prova\n"
        "  email: prova@example.com\n"
        "  pec: prova@pec.example.com\n"
        "  telefono: 000 000 000\n",
        encoding="utf-8",
    )

    faqs = load_static_faqs(faq_file)
    contacts = load_office_contacts(contact_file)

    assert [(faq.question, faq.answer) for faq in faqs] == [
        ("Domanda di prova?", "Risposta di prova.")
    ]
    assert [(c.office, c.email, c.phone) for c in contacts] == [
        ("Comune di Prova – Ufficio di Prova", "prova@example.com", "000 000 000")
    ]
