"""Issue #46: lot reads and writes of `MunicipalityDAO` (RF_GCO_6) on the seed data (SQLite).

"Cicciano Solare" has one active enrollment, Giulia's, in no lot; each test adds the
enrollments it needs. "Lotto 1" of "Ottaviano Solare 2027" has 8 enrollments and an offer.
"""

import datetime
from unittest.mock import patch

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from dao.municipality_dao import MunicipalityDAO
from dao.municipality_dao_interface import (
    ENROLLMENT_IN_ANOTHER_LOT_MESSAGE,
    LOT_CLOSED_MESSAGE,
    LOT_HAS_OFFERS_MESSAGE,
)
from errors import ConflictError, DatabaseConnectionError, DataPersistenceError
from models import (
    Campaign,
    Citizen,
    Enrollment,
    EnrollmentStatus,
    Installer,
    Lot,
    LotStatus,
    Offer,
    OfferStatus,
    Package,
)
from models.associations import lot_package
from seed import seed_database


@pytest.fixture
def seeded(database):
    seed_database()
    return database


def _campaign(database, name="Cicciano Solare"):
    return database.session.query(Campaign).filter_by(name=name).one()


def _package(database, name="Solo impianto"):
    return database.session.query(Package).filter_by(name=name).one()


def _enroll(database, campaign, status=EnrollmentStatus.ACTIVE, lot=None):
    giulia = database.session.query(Citizen).filter_by(email="giulia@example.com").one()
    enrollment = Enrollment(
        enrollment_date=datetime.date(2026, 11, 25),
        status=status,
        citizen=giulia,
        campaign=campaign,
        package=_package(database),
        lot=lot,
    )
    database.session.add(enrollment)
    database.session.commit()
    return enrollment.id


def _new_lot(database, campaign, name="Lotto Centro"):
    return Lot(
        name=name,
        member_count=2,
        total_power_kwp=5.5,
        latitude=40.96,
        longitude=14.54,
        status=LotStatus.OPEN,
        offers_closing_date=datetime.date(2027, 1, 20),
        campaign=campaign,
        packages=[_package(database)],
    )


def _lot_ids(database, *enrollment_ids):
    database.session.expire_all()
    return [database.session.get(Enrollment, item).lot_id for item in enrollment_ids]


def _count(database, table_or_model):
    return database.session.scalar(select(func.count()).select_from(table_or_model))


def test_rf_gco_6_save_lot_saves_the_lot_its_packages_and_enrollments(seeded):
    campaign = _campaign(seeded)
    first, second = _enroll(seeded, campaign), _enroll(seeded, campaign)

    lot = MunicipalityDAO().save_lot(_new_lot(seeded, campaign), [first, second])

    seeded.session.expire_all()
    saved = seeded.session.get(Lot, lot.id)
    assert (saved.name, saved.campaign_id, saved.status) == (
        "Lotto Centro",
        campaign.id,
        LotStatus.OPEN,
    )
    assert [package.name for package in saved.packages] == ["Solo impianto"]
    assert _lot_ids(seeded, first, second) == [lot.id, lot.id]


def test_rf_gco_6_save_lot_on_update_releases_the_enrollments_left_out(seeded):
    campaign = _campaign(seeded)
    first, second, third = (_enroll(seeded, campaign) for _ in range(3))
    dao = MunicipalityDAO()
    lot = dao.save_lot(_new_lot(seeded, campaign), [first, second])

    lot = dao.get_lot(lot.id)
    lot.member_count = 2
    dao.save_lot(lot, [second, third])

    assert _lot_ids(seeded, first, second, third) == [None, lot.id, lot.id]


def test_rf_gco_6_save_lot_refuses_an_enrollment_of_another_lot(seeded):
    campaign = _campaign(seeded)
    first, second = _enroll(seeded, campaign), _enroll(seeded, campaign)
    dao = MunicipalityDAO()
    other = dao.save_lot(_new_lot(seeded, campaign, "Lotto Nord"), [first])
    lots = _count(seeded, Lot)

    with pytest.raises(ConflictError) as raised:
        dao.save_lot(_new_lot(seeded, campaign), [first, second])

    assert raised.value.message == ENROLLMENT_IN_ANOTHER_LOT_MESSAGE
    assert raised.value.fields == ["enrollment_ids"]
    assert _count(seeded, Lot) == lots
    assert _lot_ids(seeded, first, second) == [other.id, None]


@pytest.mark.parametrize("case", ["withdrawn", "other_campaign"])
def test_rf_gco_6_save_lot_refuses_an_enrollment_that_cannot_join(seeded, case):
    campaign = _campaign(seeded)
    free = _enroll(seeded, campaign)
    if case == "withdrawn":
        refused = _enroll(seeded, campaign, EnrollmentStatus.WITHDRAWN)
    else:
        refused = _enroll(seeded, _campaign(seeded, "Battipaglia Sole"))
    lots, links = _count(seeded, Lot), _count(seeded, lot_package)

    with pytest.raises(ConflictError):
        MunicipalityDAO().save_lot(_new_lot(seeded, campaign), [free, refused])

    assert (_count(seeded, Lot), _count(seeded, lot_package)) == (lots, links)
    assert _lot_ids(seeded, free, refused) == [None, None]


def test_rf_gco_6_save_lot_counts_a_repeated_id_once(seeded):
    campaign = _campaign(seeded)
    first = _enroll(seeded, campaign)

    lot = MunicipalityDAO().save_lot(_new_lot(seeded, campaign), [first, first])

    assert _lot_ids(seeded, first) == [lot.id]


def test_rf_gco_6_save_lot_rolls_back_when_the_commit_fails(seeded, mocker):
    campaign = _campaign(seeded)
    first = _enroll(seeded, campaign)
    lots = _count(seeded, Lot)
    mocker.patch.object(
        seeded.session,
        "commit",
        side_effect=OperationalError("COMMIT", {}, Exception("connection lost")),
    )

    with pytest.raises(DataPersistenceError):
        MunicipalityDAO().save_lot(_new_lot(seeded, campaign), [first])

    mocker.stopall()
    assert _count(seeded, Lot) == lots
    assert _lot_ids(seeded, first) == [None]


def test_rf_gco_6_get_lot_returns_the_lot_with_campaign_and_packages(seeded):
    lot_id = seeded.session.query(Lot).filter_by(name="Lotto 2").one().id
    seeded.session.expire_all()

    lot = MunicipalityDAO().get_lot(lot_id)

    assert lot.name == "Lotto 2"
    assert lot.campaign.name == "Ottaviano Solare 2027"
    assert sorted(package.name for package in lot.packages) == [
        "Impianto + batteria",
        "Solo impianto",
    ]


def test_rf_gco_6_get_lot_of_an_unknown_id_is_none(seeded):
    assert MunicipalityDAO().get_lot(999999) is None


def test_rf_gco_6_get_lot_database_error(seeded):
    dao = MunicipalityDAO()
    error = OperationalError("SELECT", {}, Exception("connection lost"))

    with (
        patch.object(dao.session, "scalar", side_effect=error),
        pytest.raises(DatabaseConnectionError),
    ):
        dao.get_lot(1)


def test_rf_gco_6_delete_lot_frees_its_enrollments_and_packages(seeded):
    campaign = _campaign(seeded)
    first, second = _enroll(seeded, campaign), _enroll(seeded, campaign)
    dao = MunicipalityDAO()
    lot = dao.save_lot(_new_lot(seeded, campaign), [first, second])
    lot_id = lot.id
    lots, links = _count(seeded, Lot), _count(seeded, lot_package)

    assert dao.delete_lot(lot_id) is True

    assert (_count(seeded, Lot), _count(seeded, lot_package)) == (lots - 1, links - 1)
    assert seeded.session.get(Lot, lot_id) is None
    assert _lot_ids(seeded, first, second) == [None, None]


def test_rf_gco_6_delete_lot_of_an_unknown_id_is_false(seeded):
    lots = _count(seeded, Lot)

    assert MunicipalityDAO().delete_lot(999999) is False
    assert _count(seeded, Lot) == lots


def test_rf_gco_6_delete_lot_rolls_back_when_the_commit_fails(seeded, mocker):
    campaign = _campaign(seeded)
    first = _enroll(seeded, campaign)
    dao = MunicipalityDAO()
    lot_id = dao.save_lot(_new_lot(seeded, campaign), [first]).id
    mocker.patch.object(
        seeded.session,
        "commit",
        side_effect=OperationalError("COMMIT", {}, Exception("connection lost")),
    )

    with pytest.raises(DataPersistenceError):
        dao.delete_lot(lot_id)

    mocker.stopall()
    seeded.session.expire_all()
    assert seeded.session.get(Lot, lot_id) is not None
    assert _lot_ids(seeded, first) == [lot_id]


# Guard under the lot row lock (PR #67 review): an offer or a closure that arrives after
# the controller's checks still stops the change.


def _saved_lot(database):
    """Save a lot of "Cicciano Solare" with two enrollments; return its id and theirs."""
    campaign = _campaign(database)
    first, second = _enroll(database, campaign), _enroll(database, campaign)
    lot_id = MunicipalityDAO().save_lot(_new_lot(database, campaign), [first, second]).id
    return lot_id, first, second


def _add_offer(database, lot_id, status=OfferStatus.SUBMITTED):
    installer = database.session.query(Installer).filter_by(vat_number="07345120631").one()
    database.session.add(
        Offer(
            price_per_kwp=1400.0,
            warranty_years=10,
            installation_days=30,
            status=status,
            lot_id=lot_id,
            installer=installer,
        )
    )
    database.session.commit()


def _close(database, lot_id):
    database.session.get(Lot, lot_id).status = LotStatus.CLOSED
    database.session.commit()


def _snapshot(database, lot_id, *enrollment_ids):
    database.session.expire_all()
    lot = database.session.get(Lot, lot_id)
    return (
        lot is not None and (lot.member_count, lot.total_power_kwp, lot.offers_closing_date),
        sorted(package.name for package in lot.packages) if lot is not None else None,
        _count(database, lot_package),
        _lot_ids(database, *enrollment_ids),
    )


def _changed(database, dao, lot_id):
    lot = dao.get_lot(lot_id)
    lot.member_count = 1
    lot.total_power_kwp = 99.0
    lot.offers_closing_date = datetime.date(2027, 1, 30)
    lot.packages = [_package(database), _package(database, "Impianto + batteria")]
    return lot


@pytest.mark.parametrize("status", [OfferStatus.SUBMITTED, OfferStatus.WITHDRAWN])
def test_rf_gco_6_save_lot_refuses_a_lot_with_an_offer(seeded, status):
    lot_id, first, second = _saved_lot(seeded)
    _add_offer(seeded, lot_id, status)
    before = _snapshot(seeded, lot_id, first, second)
    dao = MunicipalityDAO()

    with pytest.raises(ConflictError) as raised:
        dao.save_lot(_changed(seeded, dao, lot_id), [second])

    assert raised.value.message == LOT_HAS_OFFERS_MESSAGE
    assert _snapshot(seeded, lot_id, first, second) == before
    assert _lot_ids(seeded, first, second) == [lot_id, lot_id]


def test_rf_gco_6_save_lot_refuses_a_closed_lot(seeded):
    lot_id, first, second = _saved_lot(seeded)
    _close(seeded, lot_id)
    before = _snapshot(seeded, lot_id, first, second)
    dao = MunicipalityDAO()

    with pytest.raises(ConflictError) as raised:
        dao.save_lot(_changed(seeded, dao, lot_id), [second])

    assert raised.value.message == LOT_CLOSED_MESSAGE
    assert _snapshot(seeded, lot_id, first, second) == before


def test_rf_gco_6_delete_lot_refuses_a_lot_with_an_offer(seeded):
    lot_id, first, second = _saved_lot(seeded)
    _add_offer(seeded, lot_id)
    before = _snapshot(seeded, lot_id, first, second)

    with pytest.raises(ConflictError) as raised:
        MunicipalityDAO().delete_lot(lot_id)

    assert raised.value.message == LOT_HAS_OFFERS_MESSAGE
    assert _snapshot(seeded, lot_id, first, second) == before
    assert seeded.session.get(Lot, lot_id) is not None


def test_rf_gco_6_delete_lot_refuses_a_closed_lot(seeded):
    lot_id, first, second = _saved_lot(seeded)
    _close(seeded, lot_id)
    before = _snapshot(seeded, lot_id, first, second)

    with pytest.raises(ConflictError) as raised:
        MunicipalityDAO().delete_lot(lot_id)

    assert raised.value.message == LOT_CLOSED_MESSAGE
    assert _snapshot(seeded, lot_id, first, second) == before


def test_rf_gco_6_new_lot_is_saved_while_another_lot_has_an_offer(seeded):
    lot_id, _, _ = _saved_lot(seeded)
    _add_offer(seeded, lot_id)
    campaign = _campaign(seeded)
    third = _enroll(seeded, campaign)

    lot = MunicipalityDAO().save_lot(_new_lot(seeded, campaign, "Lotto Sud"), [third])

    assert _lot_ids(seeded, third) == [lot.id]
    assert lot.id != lot_id


def test_rf_gco_6_guard_locks_the_lot_row_for_update(seeded):
    lot_id, first, second = _saved_lot(seeded)
    dao = MunicipalityDAO()
    statements = []
    original = seeded.session.scalar

    def recording(statement, *args, **kwargs):
        statements.append(statement)
        return original(statement, *args, **kwargs)

    with patch.object(seeded.session, "scalar", side_effect=recording):
        assert dao.delete_lot(lot_id) is True

    assert statements[0]._for_update_arg is not None
    assert _lot_ids(seeded, first, second) == [None, None]
