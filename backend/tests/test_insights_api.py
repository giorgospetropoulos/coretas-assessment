"""GET /api/insights over the real seeded data, with a fixed USD->EUR rate of 0.9."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.http.dependencies import get_today
from app.main import create_app

WEEK = {"start": "2026-11-23", "end": "2026-11-29"}
FITNESS_APPAREL_BROAD = "120214857360010474"


class FixedRate:
    def fetch_usd_eur_rates(self, start, end):
        return {start: Decimal("0.9")}


@pytest.fixture(scope="module")
def client():
    app = create_app(rate_source=FixedRate())
    app.dependency_overrides[get_today] = lambda: date(2026, 12, 2)
    with TestClient(app) as client:
        yield client


def get_insights(client, **params):
    response = client.get("/api/insights", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_week_returns_the_expected_insights(client):
    body = get_insights(client, **WEEK)

    assert (body["start"], body["end"], body["currency"], body["fx_source"]) == (
        "2026-11-23",
        "2026-11-29",
        "EUR",
        "ecb",
    )
    assert [(i["rule"], i["campaign_name"]) for i in body["insights"]] == [
        ("low_ctr", "Sales | Fitness Apparel | Broad"),
        ("low_value", "PMax | Kids Sportswear"),
        ("low_value", "Search | Competitors"),
        ("low_value", "Sales | Fitness Apparel | Broad"),
        ("low_value", "Sales | Kids Sportswear"),
    ]
    assert set(body["insights"][0]) == {
        "rule",
        "platform",
        "campaign_id",
        "campaign_name",
        "issue",
        "suggestion",
        "reason",
    }


def test_insight_numbers_match_the_dashboard(client):
    insights = get_insights(client, **WEEK)["insights"]
    campaigns = client.get("/api/campaigns", params=WEEK).json()["campaigns"]
    spend = next(c["spend"] for c in campaigns if c["campaign_id"] == FITNESS_APPAREL_BROAD)
    low_value = next(
        i
        for i in insights
        if i["rule"] == "low_value" and i["campaign_id"] == FITNESS_APPAREL_BROAD
    )

    assert spend == 1439.65
    assert "(spend 1,439.65 EUR)" in low_value["reason"]


def test_currency_is_used_in_the_texts(client):
    insights = get_insights(client, **WEEK, currency="USD")["insights"]
    low_value = [i for i in insights if i["rule"] == "low_value"]
    assert all(" USD per USD " in i["reason"] for i in low_value)


def test_range_without_data_has_no_insights(client):
    assert get_insights(client, start="2026-12-01", end="2026-12-02")["insights"] == []


def test_default_range_is_the_last_seven_days_up_to_today(client):
    body = get_insights(client)
    assert (body["start"], body["end"]) == ("2026-11-26", "2026-12-02")


@pytest.mark.parametrize(
    "params",
    [{"currency": "GBP"}, {"start": "2026-11-29", "end": "2026-11-23"}, {"end": "nope"}],
)
def test_invalid_parameters_are_rejected(client, params):
    assert client.get("/api/insights", params=params).status_code == 422
