"""GET /api/campaigns over the real seeded data, with a fixed USD->EUR rate of 0.9."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.http.dependencies import get_today
from app.main import create_app

WEEK = {"start": "2026-11-23", "end": "2026-11-29"}
USD_CAMPAIGNS = {"120215930125540101", "120215930125540102"}


class FixedRate:
    def fetch_usd_eur_rates(self, start, end):
        return {start: Decimal("0.9")}


@pytest.fixture(scope="module")
def client():
    app = create_app(rate_source=FixedRate())
    app.dependency_overrides[get_today] = lambda: date(2026, 12, 2)
    with TestClient(app) as client:
        yield client


def get_report(client, **params):
    response = client.get("/api/campaigns", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def total_spend(campaigns, predicate=lambda c: True):
    return round(sum(c["spend"] for c in campaigns if predicate(c)), 2)


def test_week_in_eur_matches_the_source_files(client):
    report = get_report(client, **WEEK, currency="EUR")
    by_id = {c["campaign_id"]: c for c in report["campaigns"]}

    assert (report["start"], report["end"], report["currency"]) == (
        "2026-11-23",
        "2026-11-29",
        "EUR",
    )
    assert report["fx_source"] == "ecb"
    assert len(report["campaigns"]) == 20
    assert all(c["currency"] == "EUR" for c in report["campaigns"])
    assert total_spend(report["campaigns"], lambda c: c["platform"] == "google") == 3524.31
    assert by_id["21458730011"]["campaign_name"] == "PMax | Running Shoes | GR"
    assert by_id["21458730024"]["status"] == "paused"


def test_totals_row_sums_the_campaigns(client):
    report = get_report(client, **WEEK)
    campaigns, totals = report["campaigns"], report["totals"]

    assert totals["spend"] == total_spend(campaigns)
    assert totals["impressions"] == sum(c["impressions"] for c in campaigns)
    assert totals["clicks"] == sum(c["clicks"] for c in campaigns)
    assert totals["ctr"] == pytest.approx(totals["clicks"] / totals["impressions"])
    assert totals["conversion_value"] == round(
        sum(c["conversion_value"] or 0 for c in campaigns), 2
    )


def test_usd_report_shows_usd_campaigns_unconverted(client):
    report = get_report(client, **WEEK, currency="USD")

    assert report["currency"] == "USD"
    assert all(c["currency"] == "USD" for c in report["campaigns"])
    assert total_spend(report["campaigns"], lambda c: c["campaign_id"] in USD_CAMPAIGNS) == 1185.50


def test_currency_defaults_to_the_configured_one(client):
    assert get_report(client, **WEEK)["currency"] == "EUR"


def test_filters_meta_leads(client):
    report = get_report(client, **WEEK, platform="meta", campaign_type="leads")

    assert len(report["campaigns"]) == 3
    assert all(c["platform"] == "meta" for c in report["campaigns"])
    assert all(c["conversion_value"] is None for c in report["campaigns"])
    assert report["totals"]["conversion_value"] == 0


def test_default_range_is_the_last_seven_days_with_data(client):
    # "today" is 2026-12-02; the data files end on 2026-11-29
    report = get_report(client)
    assert (report["start"], report["end"]) == ("2026-11-23", "2026-11-29")


def test_end_only_gives_the_seven_days_before_it(client):
    report = get_report(client, end="2026-11-29")
    assert (report["start"], report["end"]) == ("2026-11-23", "2026-11-29")


def test_range_without_data_lists_every_campaign_with_zeros(client):
    report = get_report(client, start="2026-12-01", end="2026-12-02")

    assert len(report["campaigns"]) == 20
    assert report["totals"]["spend"] == 0
    assert all(c["impressions"] == 0 for c in report["campaigns"])


@pytest.mark.parametrize(
    "params",
    [
        {"currency": "GBP"},
        {"platform": "tiktok"},
        {"campaign_type": "display"},
        {"start": "not-a-date"},
        {"start": "2026-11-29", "end": "2026-11-23"},
    ],
)
def test_invalid_parameters_are_rejected(client, params):
    assert client.get("/api/campaigns", params=params).status_code == 422


def test_start_after_end_explains_the_problem(client):
    response = client.get("/api/campaigns", params={"start": "2026-11-29", "end": "2026-11-23"})
    assert "must be on or before" in response.json()["detail"]
