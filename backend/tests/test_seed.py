"""Seed the real data files into a temporary database and check the result."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.config import get_settings
from app.domain.services.seed_service import SeedError, seed
from app.main import create_app
from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository
from app.repositories.tables import CampaignDailyMetric as Row

META_TOTAL_ROW_SPEND_CENTS = 1_412_019  # the CSV's own "Total" row: 14,120.19


@pytest.fixture
def session(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'seed.db'}")
    reset_database(engine)
    with create_session_factory(engine)() as session:
        yield session
    engine.dispose()


@pytest.fixture
def report(session):
    return seed(get_settings().data_dir, MetricsRepository(session))


def count_rows(session, *conditions) -> int:
    query = select(func.count()).select_from(Row)
    if conditions:
        query = query.where(*conditions)
    return session.scalar(query)


def test_report_counts_rows_and_issues(report):
    # 141 records per file: one Google duplicate and one Meta "Total" row are dropped.
    assert report.rows_by_platform == {"google": 140, "meta": 140}
    assert [(i.platform, i.kind) for i in report.issues] == [
        ("google", "duplicate_row"),
        ("meta", "summary_row"),
    ]


def test_database_holds_every_row(session, report):
    assert count_rows(session, Row.platform == "google") == 140
    assert count_rows(session, Row.platform == "meta") == 140


def test_meta_spend_matches_the_files_total_row(session, report):
    total = session.scalar(select(func.sum(Row.spend)).where(Row.platform == "meta"))
    assert total == META_TOTAL_ROW_SPEND_CENTS


def test_duplicated_google_day_is_stored_once(session, report):
    assert (
        count_rows(session, Row.campaign_id == "21458730012", Row.date == date(2026, 11, 25)) == 1
    )


def test_paused_zero_day_has_zero_ctr(session, report):
    row = session.get(Row, ("google", "21458730024", date(2026, 11, 25)))
    assert row.status == "paused"
    assert row.impressions == 0
    assert row.ctr == 0.0


def test_leads_rows_have_no_conversion_value(session, report):
    row = session.get(Row, ("meta", "120214857360010478", date(2026, 11, 20)))
    assert row.campaign_type == "leads"
    assert row.conversion_value is None
    assert row.conversions > 0


def test_usd_campaigns_keep_their_currency(session, report):
    usd_ids = {"120215930125540101", "120215930125540102"}
    assert count_rows(session, Row.currency == "USD") == 28
    assert set(session.scalars(select(Row.campaign_id).where(Row.currency == "USD"))) == usd_ids


def test_reset_and_seed_again_gives_the_same_rows(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'twice.db'}")
    session_factory = create_session_factory(engine)
    for _ in range(2):
        reset_database(engine)
        with session_factory() as session:
            seed(get_settings().data_dir, MetricsRepository(session))
    with session_factory() as session:
        assert count_rows(session) == 280
    engine.dispose()


def test_missing_data_file_is_a_clear_error(tmp_path, session):
    with pytest.raises(SeedError, match="Data file not found"):
        seed(tmp_path, MetricsRepository(session))


def test_app_startup_seeds_the_database():
    with TestClient(create_app()) as client:
        with client.app.state.session_factory() as session:
            assert count_rows(session) == 280
