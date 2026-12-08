"""Test data and the `flask --app app seed` command (`docs/conventions.md` section 7).

The data are fictional and come from the RAD scenarios, except the static FAQs and the office
contacts, which are read from the YAML files of the knowledge base. The command empties every
table first, so running it twice gives the same data. Run `flask --app app db upgrade` before it.
"""

import datetime
from pathlib import Path

import click
import yaml
from flask import Flask
from flask.cli import with_appcontext
from werkzeug.security import generate_password_hash

from dao.base import transaction
from extensions import db
from models import (
    Campaign,
    CampaignStatus,
    Citizen,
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
    OfferStatus,
    OfficeContact,
    Package,
    Property,
    Region,
    Role,
    StaticFaq,
)

# Same fictional password for every test account; never use it outside development.
SEED_PASSWORD = "BrightSide2026"

KNOWLEDGE_BASE = Path(__file__).resolve().parent.parent / "knowledge_base"
"""The folder of the knowledge base, with the static FAQs and the office contacts."""


def load_static_faqs(path: Path = KNOWLEDGE_BASE / "faq.yaml") -> list[StaticFaq]:
    """Read the static FAQs of a knowledge base file (`RNF_AF_7`).

    Args:
        path: The YAML file, with one `domanda`/`risposta` entry per FAQ.

    Returns:
        One `StaticFaq` per entry, in the order of the file.
    """
    return [
        StaticFaq(question=entry["domanda"].strip(), answer=entry["risposta"].strip())
        for entry in yaml.safe_load(path.read_text(encoding="utf-8")) or []
    ]


def load_office_contacts(path: Path = KNOWLEDGE_BASE / "contatti.yaml") -> list[OfficeContact]:
    """Read the public offices of a knowledge base file (`RF_AI_6`).

    The name of the office joins the authority and the office with a dash; `pec` and `fonte`
    stay in the file.

    Args:
        path: The YAML file, with one entry per office.

    Returns:
        One `OfficeContact` per entry, in the order of the file.
    """
    return [
        OfficeContact(
            office=f"{entry['ente']} – {entry['ufficio']}",
            email=entry["email"].strip(),
            phone=entry["telefono"].strip(),
        )
        for entry in yaml.safe_load(path.read_text(encoding="utf-8")) or []
    ]


def _credentials(username: str, role: Role) -> Credentials:
    """Build the credentials of a test account, with the password hashed."""
    return Credentials(
        username=username, password_hash=generate_password_hash(SEED_PASSWORD), role=role
    )


# Members of the lots of "Ottaviano Solare 2027" (UC_GI_1): name and surname of each one.
LOT_MEMBERS = (
    ("Antonio", "Russo"),
    ("Maria", "Esposito"),
    ("Giuseppe", "Romano"),
    ("Anna", "Ferrara"),
    ("Salvatore", "Gallo"),
    ("Rosa", "De Luca"),
    ("Vincenzo", "Coppola"),
    ("Carmela", "Amato"),
    ("Francesco", "Iovine"),
    ("Teresa", "Barbato"),
    ("Luigi", "Sorrentino"),
    ("Lucia", "Ambrosio"),
    ("Pasquale", "Cirillo"),
    ("Assunta", "Palumbo"),
    ("Ciro", "Annunziata"),
    ("Concetta", "Napolitano"),
    ("Raffaele", "Ruggiero"),
    ("Immacolata", "Caiazzo"),
    ("Gennaro", "Iervolino"),
    ("Angela", "Boccia"),
    ("Michele", "Allocca"),
    ("Filomena", "Ranieri"),
    ("Domenico", "Saviano"),
    ("Giovanna", "Fusco"),
    ("Carmine", "Nappi"),
    ("Rita", "Auricchio"),
)


def _lot_enrollments(
    lot: Lot, packages: list[Package], password_hash: str, first: int
) -> list[Enrollment]:
    """Build the active enrollments of a lot of "Ottaviano Solare 2027", one per member.

    Each member is a citizen with an account; `packages` holds the package of each one.

    Args:
        lot: The lot, with its campaign.
        packages: The package chosen by each member, in order.
        password_hash: The hash of `SEED_PASSWORD`, computed once for every member.
        first: Index in `LOT_MEMBERS` of the first member of the lot.
    """
    enrollments = []
    for index, package in enumerate(packages, start=first):
        first_name, last_name = LOT_MEMBERS[index]
        email = f"aderente{index + 1:02d}@example.com"
        member = Citizen(
            first_name=first_name,
            last_name=last_name,
            email=email,
            isee_band=None,
            credentials=Credentials(username=email, password_hash=password_hash, role=Role.CITIZEN),
        )
        enrollments.append(
            Enrollment(
                enrollment_date=datetime.date(2026, 11, 16) + datetime.timedelta(days=index % 10),
                status=EnrollmentStatus.ACTIVE,
                citizen=member,
                campaign=lot.campaign,
                package=package,
                lot=lot,
            )
        )
    return enrollments


# Enrollments of "Cicciano Solare" in no lot yet, to form lots from (RF_GCO_6, issue #46):
# name, surname, address, latitude, longitude, system size (kWp), with a battery or not.
FREE_MEMBERS = (
    ("Alfonso", "Carbone", "Via Garibaldi 4, 80033 Cicciano (NA)", 40.9641, 14.5352, 3.0, False),
    ("Elena", "Marino", "Via Nazionale 21, 80033 Cicciano (NA)", 40.9587, 14.5419, 4.5, True),
    (
        "Roberto",
        "Santoro",
        "Via Vittorio Veneto 8, 80033 Cicciano (NA)",
        40.9665,
        14.5401,
        2.8,
        False,
    ),
    (
        "Silvana",
        "Picone",
        "Via Cesare Battisti 15, 80033 Cicciano (NA)",
        40.9603,
        14.5326,
        6.0,
        True,
    ),
    ("Marco", "D'Avanzo", "Via San Barbato 3, 80033 Cicciano (NA)", 40.9558, 14.5367, 3.5, False),
    ("Paola", "Tufano", "Via Roma 52, 80033 Cicciano (NA)", 40.9631, 14.5394, 5.2, True),
    ("Nicola", "Ferraro", "Via Camposano 11, 80033 Cicciano (NA)", 40.9679, 14.5448, 4.0, False),
    ("Daniela", "Russo", "Via Tavernanova 6, 80033 Cicciano (NA)", 40.9572, 14.5463, 2.5, True),
    ("Stefano", "Vitale", "Via Fontanelle 19, 80033 Cicciano (NA)", 40.9619, 14.5481, 3.8, False),
)


def _free_enrollments(
    campaign: Campaign, solo: Package, battery: Package, password_hash: str, first: int
) -> list:
    """Build the citizens of `FREE_MEMBERS` with their home, energy sheet and enrollment.

    Each enrollment is active, in "Cicciano Solare" and in no lot; the e-mails continue the
    numbering of `LOT_MEMBERS` from `first`.

    Returns:
        The properties, energy sheets and enrollments, ready to add to the session.
    """
    rows = []
    for index, member in enumerate(FREE_MEMBERS, start=first):
        first_name, last_name, address, latitude, longitude, system_size, with_battery = member
        email = f"aderente{index + 1:02d}@example.com"
        citizen = Citizen(
            first_name=first_name,
            last_name=last_name,
            email=email,
            isee_band=None,
            credentials=Credentials(username=email, password_hash=password_hash, role=Role.CITIZEN),
        )
        home = Property(
            address=address,
            roof_type="a falda",
            roof_orientation="sud",
            latitude=latitude,
            longitude=longitude,
            citizen=citizen,
            municipality=campaign.municipality,
        )
        sheet = EnergySheet(
            generation_date=datetime.date(2026, 11, 10) + datetime.timedelta(days=index % 5),
            system_size=system_size,
            property=home,
            citizen=citizen,
        )
        enrollment = Enrollment(
            enrollment_date=datetime.date(2026, 11, 12) + datetime.timedelta(days=index % 5),
            status=EnrollmentStatus.ACTIVE,
            citizen=citizen,
            campaign=campaign,
            package=battery if with_battery else solo,
            energy_sheet=sheet,
        )
        rows += [home, sheet, enrollment]
    return rows


def clear_database() -> None:
    """Delete every row of every table, children first."""
    for table in reversed(db.metadata.sorted_tables):
        db.session.execute(table.delete())


def seed_database() -> None:
    """Empty the database and load the test data in one transaction.

    Raises:
        DataPersistenceError: The database refused the data.
    """
    with transaction() as session:
        clear_database()

        session.add(_credentials("admin@example.com", Role.ADMIN))

        campania = Region(
            name="Regione Campania",
            email="regione.campania@example.com",
            credentials=_credentials("regione.campania@example.com", Role.REGION),
        )
        cicciano = Municipality(
            name="Cicciano",
            province="NA",
            email="comune.cicciano@example.com",
            region=campania,
            credentials=_credentials("comune.cicciano@example.com", Role.MUNICIPALITY),
        )
        ottaviano = Municipality(
            name="Ottaviano",
            province="NA",
            email="comune.ottaviano@example.com",
            region=campania,
            credentials=_credentials("comune.ottaviano@example.com", Role.MUNICIPALITY),
        )
        solesud = Installer(
            company_name="SoleSud S.r.l.",
            vat_number="01234567890",
            certified_email="solesud@pec.example.com",
            contact_person="Vincenzo",
            operating_area="Campania",
            region=campania,
            credentials=_credentials("solesud@example.com", Role.INSTALLER),
        )
        vesuviana = Installer(
            company_name="Fotovoltaica Vesuviana S.r.l.",
            vat_number="07345120631",
            certified_email="vesuviana@pec.example.com",
            contact_person="Roberto",
            operating_area="Napoli",
            region=campania,
            credentials=_credentials("vesuviana@example.com", Role.INSTALLER),
        )
        giulia = Citizen(
            first_name="Giulia",
            last_name="Esposito",
            email="giulia@example.com",
            isee_band=IseeBand.LOWER_MIDDLE,
            credentials=_credentials("giulia@example.com", Role.CITIZEN),
        )
        session.add_all([campania, cicciano, ottaviano, solesud, vesuviana, giulia])

        solo = Package(name="Solo impianto", description="Impianto fotovoltaico senza accumulo")
        battery = Package(
            name="Impianto + batteria", description="Impianto fotovoltaico con batteria di accumulo"
        )
        cicciano_solare = Campaign(
            name="Cicciano Solare",
            opening_date=datetime.date(2026, 11, 1),
            closing_date=datetime.date(2027, 1, 31),
            min_enrollments=50,
            status=CampaignStatus.OPEN,
            municipality=cicciano,
            packages=[solo, battery],
        )
        ottaviano_solare = Campaign(
            name="Ottaviano Solare 2027",
            opening_date=datetime.date(2026, 11, 15),
            closing_date=datetime.date(2027, 3, 31),
            min_enrollments=30,
            status=CampaignStatus.OPEN,
            municipality=ottaviano,
            packages=[solo, battery],
        )
        lot_1 = Lot(
            name="Lotto 1",
            member_count=8,
            total_power_kwp=36.0,
            latitude=40.8497,
            longitude=14.4785,
            status=LotStatus.OPEN,
            offers_closing_date=datetime.date(2027, 3, 20),
            campaign=ottaviano_solare,
            packages=[solo],
        )
        lot_2 = Lot(
            name="Lotto 2",
            member_count=12,
            total_power_kwp=54.0,
            latitude=40.8556,
            longitude=14.4870,
            status=LotStatus.OPEN,
            offers_closing_date=datetime.date(2027, 3, 20),
            campaign=ottaviano_solare,
            packages=[solo, battery],
        )
        offer = Offer(
            price_per_kwp=1450.0,
            warranty_years=10,
            installation_days=45,
            status=OfferStatus.SUBMITTED,
            lot=lot_1,
            installer=solesud,
        )
        session.add_all([cicciano_solare, ottaviano_solare, lot_1, lot_2, offer])

        # UC_GI_1 (test plan C10_TP 9.2, issue #45): a closed lot, the members of the lots
        # of Ottaviano by package, a scheduled campaign in Nola and an open one in
        # Battipaglia (province of Salerno, outside the area of Fotovoltaica Vesuviana).
        lot_3 = Lot(
            name="Lotto 3",
            member_count=6,
            total_power_kwp=27.0,
            latitude=40.8440,
            longitude=14.4690,
            status=LotStatus.CLOSED,
            offers_closing_date=datetime.date(2027, 3, 20),
            campaign=ottaviano_solare,
            packages=[solo, battery],
        )
        member_hash = generate_password_hash(SEED_PASSWORD)
        members = (
            _lot_enrollments(lot_1, [solo] * 8, member_hash, 0)
            + _lot_enrollments(lot_2, [solo] * 5 + [battery] * 7, member_hash, 8)
            + _lot_enrollments(lot_3, [solo] * 4 + [battery] * 2, member_hash, 20)
        )
        nola = Municipality(
            name="Nola",
            province="NA",
            email="comune.nola@example.com",
            region=campania,
            credentials=_credentials("comune.nola@example.com", Role.MUNICIPALITY),
        )
        battipaglia = Municipality(
            name="Battipaglia",
            province="SA",
            email="comune.battipaglia@example.com",
            region=campania,
            credentials=_credentials("comune.battipaglia@example.com", Role.MUNICIPALITY),
        )
        nola_energia = Campaign(
            name="Nola Energia 2027",
            opening_date=datetime.date(2027, 3, 1),
            closing_date=datetime.date(2027, 3, 31),
            min_enrollments=40,
            status=CampaignStatus.SCHEDULED,
            municipality=nola,
            packages=[solo, battery],
        )
        battipaglia_sole = Campaign(
            name="Battipaglia Sole",
            opening_date=datetime.date(2026, 11, 10),
            closing_date=datetime.date(2027, 2, 15),
            min_enrollments=25,
            status=CampaignStatus.OPEN,
            municipality=battipaglia,
            packages=[solo],
        )
        session.add_all([lot_3, *members, nola, battipaglia, nola_energia, battipaglia_sole])

        home = Property(
            address="Via Roma 10, 80033 Cicciano (NA)",
            roof_type="A falda",
            roof_orientation="Sud",
            available_area=30.0,
            contracted_power=3.0,
            annual_consumption=3200.0,
            latitude=40.9622,
            longitude=14.5378,
            citizen=giulia,
            municipality=cicciano,
        )
        sheet = EnergySheet(
            generation_date=datetime.date(2026, 11, 20),
            system_size=2.5,
            battery_benefit="Con una batteria da 5 kWh l'autoconsumo sale dal 35% al 70%",
            incentives="Detrazione fiscale del 50% in 10 anni",
            rec_zone="CER Cicciano",
            property=home,
            citizen=giulia,
        )
        enrollment = Enrollment(
            enrollment_date=datetime.date(2026, 11, 21),
            status=EnrollmentStatus.ACTIVE,
            citizen=giulia,
            campaign=cicciano_solare,
            package=battery,
            energy_sheet=sheet,
        )
        session.add_all([home, sheet, enrollment])

        # RF_GCO_6 (issue #46): geocoded enrollments of Cicciano in no lot.
        session.add_all(
            _free_enrollments(cicciano_solare, solo, battery, member_hash, len(LOT_MEMBERS))
        )

        session.add_all(
            [
                *load_office_contacts(),
                *load_static_faqs(),
                KnowledgeBaseContent(
                    title="Acquisto di gruppo",
                    topic="Campagne",
                    text="Le campagne comunali raggruppano i cittadini in lotti per ottenere "
                    "offerte migliori dagli installatori.",
                ),
            ]
        )


@click.command("seed")
@with_appcontext
def seed_command() -> None:
    """Empty the database and load the test data."""
    seed_database()
    click.echo("Dati di test caricati.")


def register_seed_command(app: Flask) -> None:
    """Add the `seed` command to the Flask CLI of the application.

    Args:
        app: The application to add the command to.
    """
    app.cli.add_command(seed_command)
