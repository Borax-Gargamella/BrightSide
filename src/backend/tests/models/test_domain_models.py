import datetime

import pytest
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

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
    KnowledgeBaseContent,
    Lot,
    LotStatus,
    Municipality,
    Offer,
    OfferStatus,
    OfficeContact,
    Package,
    Property,
    Question,
    QuestionCategory,
    Region,
    Role,
    StaticFaq,
)


def _credentials(username, role):
    return Credentials(
        username=username, password_hash=generate_password_hash("Password1"), role=role
    )


@pytest.fixture
def territory(database):
    region = Region(
        name="Regione Campania",
        email="regione@example.com",
        credentials=_credentials("regione@example.com", Role.REGION),
    )
    municipality = Municipality(
        name="Ottaviano",
        province="NA",
        email="comune@example.com",
        region=region,
        credentials=_credentials("comune@example.com", Role.MUNICIPALITY),
    )
    installer = Installer(
        company_name="SoleSud S.r.l.",
        vat_number="01234567890",
        certified_email="solesud@pec.example.com",
        contact_person="Vincenzo",
        operating_area="Salerno",
        region=region,
        credentials=_credentials("solesud@example.com", Role.INSTALLER),
    )
    citizen = Citizen(
        first_name="Giulia",
        last_name="Esposito",
        email="giulia@example.com",
        credentials=_credentials("giulia@example.com", Role.CITIZEN),
    )
    database.session.add_all([region, municipality, installer, citizen])
    database.session.commit()
    return {"municipality": municipality, "installer": installer, "citizen": citizen}


def test_one_row_per_domain_model_is_saved_and_read_back(database, territory):
    solo = Package(name="Solo impianto", description="Impianto fotovoltaico")
    battery = Package(name="Impianto + batteria", description="Impianto con accumulo")
    campaign = Campaign(
        name="Ottaviano Solare 2027",
        opening_date=datetime.date(2027, 1, 10),
        closing_date=datetime.date(2027, 3, 31),
        min_enrollments=30,
        status=CampaignStatus.OPEN,
        municipality=territory["municipality"],
        packages=[solo, battery],
    )
    lot = Lot(
        name="Lotto 2",
        member_count=12,
        total_power_kwp=54.0,
        latitude=40.85,
        longitude=14.48,
        status=LotStatus.OPEN,
        offers_closing_date=datetime.date(2027, 3, 20),
        campaign=campaign,
        packages=[solo, battery],
    )
    offer = Offer(
        price_per_kwp=1500.0,
        warranty_years=10,
        installation_days=30,
        status=OfferStatus.SUBMITTED,
        lot=lot,
        installer=territory["installer"],
    )
    home = Property(
        address="Via Roma 1, Ottaviano",
        roof_type="a falda",
        roof_orientation="Sud",
        available_area=30.0,
        contracted_power=3.0,
        annual_consumption=3200.0,
        latitude=40.85,
        longitude=14.48,
        citizen=territory["citizen"],
    )
    sheet = EnergySheet(
        generation_date=datetime.date(2027, 1, 15),
        system_size=3.0,
        battery_benefit="Autoconsumo più alto",
        incentives="Detrazione fiscale",
        rec_zone="CER Ottaviano",
        property=home,
        citizen=territory["citizen"],
    )
    enrollment = Enrollment(
        enrollment_date=datetime.date(2027, 1, 16),
        status=EnrollmentStatus.ACTIVE,
        citizen=territory["citizen"],
        campaign=campaign,
        package=battery,
        energy_sheet=sheet,
        lot=lot,
    )
    database.session.add_all([campaign, lot, offer, home, sheet, enrollment])
    database.session.commit()
    database.session.expire_all()

    saved_campaign = database.session.query(Campaign).one()
    assert saved_campaign.status is CampaignStatus.OPEN
    assert saved_campaign.municipality.name == "Ottaviano"
    assert sorted(p.name for p in saved_campaign.packages) == [
        "Impianto + batteria",
        "Solo impianto",
    ]
    saved_lot = saved_campaign.lots[0]
    assert saved_lot.offers_closing_date == datetime.date(2027, 3, 20)
    assert len(saved_lot.packages) == 2
    assert saved_lot.offers[0].installer.company_name == "SoleSud S.r.l."
    saved_home = database.session.query(Property).one()
    assert (saved_home.latitude, saved_home.longitude) == (40.85, 14.48)
    assert saved_home.energy_sheets[0].citizen.first_name == "Giulia"
    saved_enrollment = saved_campaign.enrollments[0]
    assert saved_enrollment.package.name == "Impianto + batteria"
    assert saved_enrollment.energy_sheet.rec_zone == "CER Ottaviano"
    assert saved_enrollment.lot.name == "Lotto 2"


def test_property_technical_data_may_be_incomplete(database, territory):
    database.session.add(Property(address="Via Roma 1", citizen=territory["citizen"]))
    database.session.commit()

    saved = database.session.query(Property).one()
    assert saved.roof_type is None
    assert saved.annual_consumption is None


def test_rf_gci_1_property_reads_back_its_municipality(database, territory):
    municipality = territory["municipality"]
    database.session.add(
        Property(address="Via Roma 1", citizen=territory["citizen"], municipality=municipality)
    )
    database.session.commit()
    municipality_id = municipality.id
    database.session.expire_all()

    saved = database.session.query(Property).one()
    assert saved.municipality.name == "Ottaviano"
    assert saved.municipality_id == municipality_id


def test_rf_gci_1_property_without_municipality_is_saved(database, territory):
    database.session.add(Property(address="Via Roma 1", citizen=territory["citizen"]))
    database.session.commit()

    saved = database.session.query(Property).one()
    assert saved.municipality_id is None
    assert saved.municipality is None


def test_an_installer_cannot_submit_two_offers_for_the_same_lot(database, territory):
    campaign = Campaign(
        name="Ottaviano Solare 2027",
        opening_date=datetime.date(2027, 1, 10),
        closing_date=datetime.date(2027, 3, 31),
        min_enrollments=30,
        status=CampaignStatus.OPEN,
        municipality=territory["municipality"],
    )
    lot = Lot(
        name="Lotto 2",
        member_count=12,
        total_power_kwp=54.0,
        latitude=40.85,
        longitude=14.48,
        status=LotStatus.OPEN,
        offers_closing_date=datetime.date(2027, 3, 20),
        campaign=campaign,
    )
    for _ in range(2):
        database.session.add(
            Offer(
                price_per_kwp=1500.0,
                warranty_years=10,
                installation_days=30,
                status=OfferStatus.SUBMITTED,
                lot=lot,
                installer=territory["installer"],
            )
        )
    with pytest.raises(IntegrityError):
        database.session.commit()


def test_one_row_per_assistant_model_is_saved_and_read_back(database):
    content = KnowledgeBaseContent(
        title="Comunità energetiche",
        topic="CER",
        text="Una CER è un gruppo di utenti che condivide energia rinnovabile.",
        embedding=[0.5] * 768,
    )
    conversation = Conversation(
        screen="energy_sheet",
        source_field="roof_type",
        started_at=datetime.datetime(2027, 1, 15, 10, 0, tzinfo=datetime.UTC),
    )
    question = Question(
        text="Che cos'è una CER?",
        validation_result="VALID",
        category=QuestionCategory.IN_SCOPE,
        conversation=conversation,
    )
    answer = Answer(
        text="Una CER è un gruppo di utenti...",
        cited_sources="Comunità energetiche",
        suggested_section="Incentivi",
        question=question,
        contents=[content],
    )
    contact = OfficeContact(
        office="Ufficio Energia", email="energia@example.com", phone="081000000"
    )
    faq = StaticFaq(question="Che cos'è BrightSide?", answer="Una piattaforma per il fotovoltaico.")
    database.session.add_all([answer, contact, faq])
    database.session.commit()
    database.session.expire_all()

    saved_conversation = database.session.query(Conversation).one()
    saved_question = saved_conversation.questions[0]
    assert saved_question.category is QuestionCategory.IN_SCOPE
    assert saved_question.answer.contents[0].title == "Comunità energetiche"
    assert database.session.query(KnowledgeBaseContent).one().embedding == [0.5] * 768
    assert database.session.query(OfficeContact).one().office == "Ufficio Energia"
    assert database.session.query(StaticFaq).one().answer.startswith("Una piattaforma")


# Every association of the class diagram, as a foreign key (table, column, target table)
# or as an association table (table, first target, second target).
FOREIGN_KEYS = [
    ("region", "credentials_id", "credentials"),
    ("municipality", "credentials_id", "credentials"),
    ("installer", "credentials_id", "credentials"),
    ("citizen", "credentials_id", "credentials"),
    ("municipality", "region_id", "region"),
    ("installer", "region_id", "region"),
    ("property", "citizen_id", "citizen"),
    ("property", "municipality_id", "municipality"),
    ("energy_sheet", "property_id", "property"),
    ("energy_sheet", "citizen_id", "citizen"),
    ("campaign", "municipality_id", "municipality"),
    ("lot", "campaign_id", "campaign"),
    ("offer", "lot_id", "lot"),
    ("offer", "installer_id", "installer"),
    ("enrollment", "citizen_id", "citizen"),
    ("enrollment", "campaign_id", "campaign"),
    ("enrollment", "package_id", "package"),
    ("enrollment", "energy_sheet_id", "energy_sheet"),
    ("enrollment", "lot_id", "lot"),
    ("question", "conversation_id", "conversation"),
    ("answer", "question_id", "question"),
]
ASSOCIATION_TABLES = [
    ("campaign_package", "campaign", "package"),
    ("lot_package", "lot", "package"),
    ("answer_content", "answer", "knowledge_base_content"),
]


@pytest.mark.parametrize(("table", "column", "target"), FOREIGN_KEYS)
def test_association_has_a_foreign_key(table, column, target):
    foreign_keys = db.metadata.tables[table].c[column].foreign_keys
    assert [fk.column.table.name for fk in foreign_keys] == [target]


@pytest.mark.parametrize(("table", "first", "second"), ASSOCIATION_TABLES)
def test_many_to_many_association_has_an_association_table(table, first, second):
    targets = {fk.column.table.name for fk in db.metadata.tables[table].foreign_keys}
    assert targets == {first, second}
