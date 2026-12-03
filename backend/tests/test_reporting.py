from datetime import date
from decimal import Decimal

import pytest

from app.domain.services.fx_service import FxService
from app.domain.services.reporting_service import build_campaign_report, default_date_range
from tests.factories import unified_row

FRI = date(2026, 11, 20)
MON = date(2026, 11, 23)
START, END = date(2026, 11, 17), date(2026, 11, 23)


@pytest.fixture
def fx():
    # USD->EUR: 0.9 up to Friday, 0.8 from Monday
    return FxService({FRI: Decimal("0.9"), MON: Decimal("0.8")}, source="ecb")


def report(latest, rows, fx, currency="EUR", **filters):
    return build_campaign_report(latest, rows, START, END, currency, fx, **filters)


def test_report_metadata(fx):
    result = report([], [], fx)
    assert (result.start, result.end, result.currency, result.fx_source) == (
        START,
        END,
        "EUR",
        "ecb",
    )
    assert result.campaigns == []
    assert result.totals.spend == 0


def test_campaign_without_rows_in_range_is_listed_with_zeros(fx):
    created = unified_row(
        campaign_id="new",
        status="created",
        date=date(2026, 12, 2),
        spend=0,
        impressions=0,
        clicks=0,
        conversions=0.0,
        conversion_value=0,
    )

    [summary] = report([created], [], fx).campaigns

    assert summary.status == "created"
    assert (summary.spend, summary.impressions, summary.clicks, summary.ctr) == (0, 0, 0, 0.0)
    assert summary.conversions == 0.0
    assert summary.conversion_value is None  # nothing reported in the range


def test_name_type_and_status_come_from_the_latest_row(fx):
    latest = unified_row(campaign_name="PMax | Running Shoes | GR", status="paused")
    older = unified_row(campaign_name="PMax | Running Shoes", status="active", date=FRI)

    [summary] = report([latest], [older], fx).campaigns

    assert (summary.campaign_name, summary.status) == ("PMax | Running Shoes | GR", "paused")


def test_metrics_are_summed_and_ctr_comes_from_the_sums(fx):
    rows = [
        unified_row(date=FRI, impressions=1000, clicks=10, spend=1000, conversions=0.33),
        unified_row(date=MON, impressions=10, clicks=10, spend=2500, conversions=0.34),
    ]

    [summary] = report([rows[-1]], rows, fx).campaigns

    assert (summary.impressions, summary.clicks, summary.spend) == (1010, 20, 3500)
    assert summary.ctr == pytest.approx(20 / 1010)  # 1.98%, not the 50.5% average of days
    assert summary.conversions == 0.67


def test_zero_impressions_give_zero_ctr(fx):
    row = unified_row(impressions=0, clicks=0)
    assert report([row], [row], fx).campaigns[0].ctr == 0.0


def test_leads_have_no_value_and_totals_add_money_only(fx):
    sales = unified_row(campaign_id="s", campaign_type="sales", conversion_value=10000)
    leads = unified_row(
        campaign_id="l", campaign_type="leads", conversions=14.0, conversion_value=None
    )

    result = report([sales, leads], [sales, leads], fx)
    by_id = {c.campaign_id: c for c in result.campaigns}

    assert by_id["l"].conversion_value is None
    assert by_id["l"].conversions == 14.0
    assert result.totals.conversion_value == 10000  # the 14 leads are not added


def test_usd_is_converted_to_eur_per_day(fx):
    rows = [
        unified_row(currency="USD", date=FRI, spend=10000, conversion_value=20000),
        unified_row(currency="USD", date=MON, spend=10000, conversion_value=20000),
    ]

    [summary] = report([rows[-1]], rows, fx, currency="EUR").campaigns

    assert summary.currency == "EUR"
    assert summary.spend == 9000 + 8000  # each day at its own rate
    assert summary.conversion_value == 18000 + 16000


def test_eur_is_converted_to_usd(fx):
    row = unified_row(currency="EUR", date=FRI, spend=9000, conversion_value=None)

    result = report([row], [row], fx, currency="USD")

    assert result.campaigns[0].spend == 10000
    assert result.campaigns[0].currency == "USD"
    assert result.totals.currency == "USD"


def test_filters_select_campaigns_and_totals_follow(fx):
    google = unified_row(platform="google", campaign_id="g", spend=100, impressions=10)
    meta_sales = unified_row(platform="meta", campaign_id="ms", campaign_type="sales", spend=200)
    meta_leads = unified_row(platform="meta", campaign_id="ml", campaign_type="leads", spend=400)
    rows = [google, meta_sales, meta_leads]

    meta = report(rows, rows, fx, platform="meta")
    leads = report(rows, rows, fx, platform="meta", campaign_type="leads")

    assert {c.campaign_id for c in meta.campaigns} == {"ms", "ml"}
    assert meta.totals.spend == 600
    assert [c.campaign_id for c in leads.campaigns] == ["ml"]
    assert leads.totals.spend == 400


def test_totals_ctr_is_recomputed_from_summed_clicks_and_impressions(fx):
    a = unified_row(campaign_id="a", impressions=1000, clicks=10)
    b = unified_row(campaign_id="b", impressions=10, clicks=10)

    totals = report([a, b], [a, b], fx).totals

    assert (totals.impressions, totals.clicks) == (1010, 20)
    assert totals.ctr == pytest.approx(20 / 1010)


def test_campaigns_are_sorted_by_platform_then_name(fx):
    rows = [
        unified_row(platform="meta", campaign_id="1", campaign_name="b"),
        unified_row(platform="google", campaign_id="2", campaign_name="Z"),
        unified_row(platform="google", campaign_id="3", campaign_name="a"),
    ]
    assert [c.campaign_id for c in report(rows, [], fx).campaigns] == ["3", "2", "1"]


def test_default_date_range_is_the_seven_days_ending_on_the_given_day():
    assert default_date_range(date(2026, 12, 2)) == (date(2026, 11, 26), date(2026, 12, 2))
