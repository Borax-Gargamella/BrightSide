"""Test data and the `flask --app app seed` command (`docs/conventions.md` section 7).

The data are fictional and come from the RAD scenarios. The command empties every table
first, so running it twice gives the same data. Run `flask --app app db upgrade` before it.
"""

import datetime

import click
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


def _credentials(username: str, role: Role) -> Credentials:
    """Build the credentials of a test account, with the password hashed."""
    return Credentials(
        username=username, password_hash=generate_password_hash(SEED_PASSWORD), role=role
    )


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
            vat_number="09876543210",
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

        session.add_all(
            [
                OfficeContact(
                    office="Ufficio Energia del Comune di Cicciano",
                    email="energia@comune.cicciano.example.com",
                    phone="081 000 0001",
                ),
                OfficeContact(
                    office="Sportello Energia della Regione Campania",
                    email="sportello.energia@regione.campania.example.com",
                    phone="081 000 0002",
                ),
                StaticFaq(
                    question="Che cos'è un acquisto di gruppo?",
                    answer="Il Comune raccoglie le adesioni dei cittadini e chiede offerte "
                    "agli installatori per tutti insieme, così il prezzo scende.",
                ),
                StaticFaq(
                    question="Che cos'è una comunità energetica (CER)?",
                    answer="Un gruppo di cittadini, imprese ed enti che condivide l'energia "
                    "prodotta da impianti rinnovabili della stessa zona.",
                ),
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
