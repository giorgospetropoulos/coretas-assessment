from datetime import date

import pytest
from sqlalchemy import func, inspect, select

from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.tables import CampaignDailyMetric

UNIFIED_SCHEMA_FIELDS = {
    "platform",
    "campaign_id",
    "campaign_name",
    "campaign_type",
    "status",
    "date",
    "spend",
    "impressions",
    "clicks",
    "ctr",
    "conversions",
    "conversion_value",
    "currency",
}


@pytest.fixture
def engine(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'test.db'}")
    yield engine
    engine.dispose()


def _row(**overrides) -> CampaignDailyMetric:
    values = dict(
        platform="google",
        campaign_id="1",
        date=date(2026, 11, 23),
        campaign_name="PMax | Test",
        campaign_type="pmax",
        status="active",
        spend=3660,
        impressions=100,
        clicks=2,
        ctr=0.02,
        conversions=1.5,
        conversion_value=None,
        currency="EUR",
    )
    values.update(overrides)
    return CampaignDailyMetric(**values)


def test_reset_creates_table_with_unified_schema_columns(engine):
    reset_database(engine)

    inspector = inspect(engine)
    columns = {c["name"]: c for c in inspector.get_columns("campaign_daily_metrics")}

    assert set(columns) == UNIFIED_SCHEMA_FIELDS
    assert columns["conversion_value"]["nullable"] is True
    assert inspector.get_pk_constraint("campaign_daily_metrics")["constrained_columns"] == [
        "platform",
        "campaign_id",
        "date",
    ]


def test_money_round_trips_as_integer_cents_and_null_value_is_kept(engine):
    reset_database(engine)
    with create_session_factory(engine)() as session:
        session.add(_row())
        session.commit()
        stored = session.scalars(select(CampaignDailyMetric)).one()

    assert stored.spend == 3660
    assert isinstance(stored.spend, int)
    assert stored.conversion_value is None


def test_reset_wipes_existing_rows(engine):
    reset_database(engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        session.add(_row())
        session.commit()

    reset_database(engine)

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(CampaignDailyMetric)) == 0
