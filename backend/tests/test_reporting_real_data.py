"""The report over the real data files matches totals computed directly from the sources."""

from datetime import date
from decimal import Decimal

import pytest

from app.config import get_settings
from app.domain.services.fx_service import FxService
from app.domain.services.reporting_service import build_campaign_report
from app.domain.services.seed_service import seed
from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository

START, END = date(2026, 11, 23), date(2026, 11, 29)
USD_CAMPAIGNS = {"120215930125540101", "120215930125540102"}


@pytest.fixture(scope="module")
def repository(tmp_path_factory):
    engine = create_db_engine(f"sqlite:///{tmp_path_factory.mktemp('real') / 'real.db'}")
    reset_database(engine)
    with create_session_factory(engine)() as session:
        repository = MetricsRepository(session)
        seed(get_settings().data_dir, repository)
        yield repository
    engine.dispose()


def build(repository, currency):
    fx = FxService({START: Decimal("0.9")}, source="fallback")
    return build_campaign_report(
        repository.fetch_latest_per_campaign(),
        repository.fetch_rows_between(START, END),
        START,
        END,
        currency,
        fx,
    )


def spend_where(report, predicate):
    return sum(c.spend for c in report.campaigns if predicate(c))


def is_meta_eur_account(campaign):
    return campaign.platform == "meta" and campaign.campaign_id not in USD_CAMPAIGNS


def test_every_campaign_is_listed(repository):
    assert len(build(repository, "EUR").campaigns) == 20


def test_spend_matches_the_source_files(repository):
    eur = build(repository, "EUR")
    usd = build(repository, "USD")

    # Google: costMicros summed over 2026-11-23..29, the duplicated 11-25 row counted once.
    assert spend_where(eur, lambda c: c.platform == "google") == 352431
    # Meta EUR account: no conversion needed.
    assert spend_where(eur, is_meta_eur_account) == 557256
    # Meta USD account, reported in USD: no conversion needed.
    assert spend_where(usd, lambda c: c.campaign_id in USD_CAMPAIGNS) == 118550


def test_current_name_and_status_are_shown(repository):
    by_id = {c.campaign_id: c for c in build(repository, "EUR").campaigns}

    assert by_id["21458730011"].campaign_name == "PMax | Running Shoes | GR"
    assert by_id["21458730024"].status == "paused"


def test_leads_campaigns_show_conversions_without_value(repository):
    leads = [c for c in build(repository, "EUR").campaigns if c.campaign_type == "leads"]

    assert len(leads) == 3
    assert all(c.conversion_value is None and c.conversions > 0 for c in leads)
