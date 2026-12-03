from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository
from tests.factories import unified_row

D22, D23, D24, D25, D26 = (date(2026, 11, d) for d in (22, 23, 24, 25, 26))


@pytest.fixture
def repository(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'repo.db'}")
    reset_database(engine)
    with create_session_factory(engine)() as session:
        yield MetricsRepository(session)
    engine.dispose()


def test_fetch_rows_between_includes_both_boundaries(repository):
    repository.add_all([unified_row(date=d) for d in (D22, D23, D24, D25, D26)])

    rows = repository.fetch_rows_between(D23, D25)

    assert [row.date for row in rows] == [D23, D24, D25]


def test_fetch_latest_per_campaign_returns_each_campaigns_last_day(repository):
    repository.add_all(
        [
            unified_row(campaign_id="g1", date=D23, campaign_name="Old name", status="active"),
            unified_row(campaign_id="g1", date=D24, campaign_name="New name", status="paused"),
            unified_row(campaign_id="g2", date=D23, campaign_name="Other"),
            # same id on another platform is a different campaign
            unified_row(platform="meta", campaign_id="g1", date=D22, campaign_type="sales"),
        ]
    )

    latest = {(r.platform, r.campaign_id): r for r in repository.fetch_latest_per_campaign()}

    assert set(latest) == {("google", "g1"), ("google", "g2"), ("meta", "g1")}
    assert (latest[("google", "g1")].campaign_name, latest[("google", "g1")].status) == (
        "New name",
        "paused",
    )
    assert latest[("meta", "g1")].date == D22


def test_last_delivery_date_skips_days_without_impressions_or_spend(repository):
    repository.add_all(
        [
            unified_row(campaign_id="g1", date=D23),
            unified_row(campaign_id="g1", date=D24, impressions=0, spend=5),  # spend only
            unified_row(campaign_id="g2", date=D26, impressions=0, spend=0),  # e.g. just created
        ]
    )

    assert repository.fetch_last_delivery_date() == D24


def test_last_delivery_date_is_none_without_data(repository):
    assert repository.fetch_last_delivery_date() is None


def test_rows_come_back_as_unified_rows_with_null_value_kept(repository):
    original = unified_row(conversion_value=None)
    repository.add_all([original])

    assert repository.fetch_rows_between(D23, D23) == [original]


def test_the_repository_still_works_after_a_failed_save(repository):
    repository.add_all([unified_row(date=D23)])

    with pytest.raises(IntegrityError):
        repository.add_all([unified_row(date=D23)])  # same campaign and day: duplicate key

    repository.add_all([unified_row(date=D24)])  # the failed transaction was rolled back
    assert [row.date for row in repository.fetch_rows_between(D22, D26)] == [D23, D24]
