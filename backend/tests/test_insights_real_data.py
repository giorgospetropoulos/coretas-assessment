"""Insights over the real data files for the last 7 days of data."""

from datetime import date
from decimal import Decimal

from app.config import get_settings
from app.domain.services.fx_service import FxService
from app.domain.services.insights_service import generate_insights
from app.domain.services.reporting_service import build_campaign_report
from app.domain.services.seed_service import seed
from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository

START, END = date(2026, 11, 23), date(2026, 11, 29)


def test_real_data_flags_the_expected_campaigns(tmp_path):
    engine = create_db_engine(f"sqlite:///{tmp_path / 'real.db'}")
    reset_database(engine)
    with create_session_factory(engine)() as session:
        repository = MetricsRepository(session)
        seed(get_settings().data_dir, repository)
        report = build_campaign_report(
            repository.fetch_latest_per_campaign(),
            repository.fetch_rows_between(START, END),
            START,
            END,
            "EUR",
            FxService({START: Decimal("0.9")}, source="fallback"),
        )
    engine.dispose()

    insights = generate_insights(report)

    assert [(i.rule, i.campaign_name) for i in insights] == [
        ("low_ctr", "Sales | Fitness Apparel | Broad"),
        ("low_value", "PMax | Kids Sportswear"),
        ("low_value", "Search | Competitors"),
        ("low_value", "Sales | Fitness Apparel | Broad"),
        ("low_value", "Sales | Kids Sportswear"),
    ]
    assert insights[0].reason.startswith("CTR 0.30% vs Meta average 0.98%")
    assert insights[3].reason.startswith("Returns 0.55 EUR per EUR vs Meta average 3.41")
