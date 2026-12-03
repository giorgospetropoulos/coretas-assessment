"""POST /api/campaigns: plan -> created campaigns -> visible in the dashboard."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.http.dependencies import get_today
from app.main import create_app

TODAY = date(2026, 12, 2)
PLAN_REQUEST = {
    "objective": "sales",
    "daily_budget": 100,
    "product_categories": ["running shoes", "sports bags"],
}


@pytest.fixture
def client():
    """A fresh app per test: startup re-seeds the database, so created campaigns don't leak."""
    app = create_app()
    app.dependency_overrides[get_today] = lambda: TODAY
    with TestClient(app) as client:
        yield client


def generated_plan(client, **overrides):
    response = client.post("/api/plans", json={**PLAN_REQUEST, **overrides})
    assert response.status_code == 200, response.text
    return response.json()["plan"]


def dashboard(client):
    return {c["campaign_id"]: c for c in client.get("/api/campaigns").json()["campaigns"]}


def test_create_all_creates_both_campaigns(client):
    response = client.post("/api/campaigns", json=generated_plan(client))

    assert response.status_code == 201, response.text
    body = response.json()
    for platform in ("google", "meta"):
        result = body[platform]
        assert result["status"] == "created"
        assert result["campaign_id"].startswith(f"{platform}-")
        assert result["campaign_name"] == "Coretas | Sales | Running Shoes, Sports Bags | GR"
        assert result["error"] is None
    assert body["google"]["request_body"]["mutateOperations"]
    assert body["meta"]["request_body"]["ad_set"]["daily_budget"] == 4000


def test_created_campaigns_appear_in_the_dashboard_with_zero_metrics(client):
    body = client.post("/api/campaigns", json=generated_plan(client)).json()

    campaigns = dashboard(client)  # every campaign is listed, whatever the range
    google, meta = campaigns[body["google"]["campaign_id"]], campaigns[body["meta"]["campaign_id"]]

    assert len(campaigns) == 22  # 20 seeded + 2 created
    assert (google["campaign_type"], meta["campaign_type"]) == ("pmax", "sales")
    for campaign in (google, meta):
        assert campaign["status"] == "created"
        assert (campaign["spend"], campaign["impressions"], campaign["clicks"]) == (0, 0, 0)
        assert campaign["ctr"] == 0
        assert campaign["conversion_value"] is None


def test_created_campaigns_do_not_move_the_default_range(client):
    client.post("/api/campaigns", json=generated_plan(client))  # rows dated today, no metrics

    report = client.get("/api/campaigns").json()

    assert (report["start"], report["end"]) == ("2026-11-23", "2026-11-29")


def test_simulated_meta_failure_does_not_block_google(client):
    response = client.post(
        "/api/campaigns", params={"simulate_failure": "meta"}, json=generated_plan(client)
    )

    assert response.status_code == 201
    body = response.json()
    assert body["google"]["status"] == "created"
    assert body["meta"]["status"] == "failed"
    assert body["meta"]["error"] == "Simulated Meta failure"
    assert body["meta"]["campaign_id"].startswith("failed-meta-")
    assert dashboard(client)[body["meta"]["campaign_id"]]["status"] == "failed"


def test_failure_setting_applies_unless_the_query_overrides_it(client):
    settings = get_settings().model_copy(update={"simulate_failure": "google"})
    client.app.dependency_overrides[get_settings] = lambda: settings
    plan = generated_plan(client)

    from_setting = client.post("/api/campaigns", json=plan).json()
    overridden = client.post(
        "/api/campaigns", params={"simulate_failure": "none"}, json=plan
    ).json()

    assert (from_setting["google"]["status"], from_setting["meta"]["status"]) == (
        "failed",
        "created",
    )
    assert (overridden["google"]["status"], overridden["meta"]["status"]) == (
        "created",
        "created",
    )


def test_an_edited_plan_is_used(client):
    plan = generated_plan(client)
    plan["creative"]["headlines"][0] = "Edited Headline"
    plan["budget_split"] = {"google": 30, "meta": 70}

    body = client.post("/api/campaigns", json=plan).json()

    link_data = body["meta"]["request_body"]["ad"]["creative"]["object_story_spec"]["link_data"]
    assert link_data["name"] == "Edited Headline"
    assert body["meta"]["request_body"]["ad_set"]["daily_budget"] == 7000


def long_headline(plan):
    plan["creative"]["headlines"][0] = "x" * 31


def split_not_adding_up(plan):
    plan["budget_split"] = {"google": 60, "meta": 30}


def unsupported_country(plan):
    plan["geo"] = ["XX"]


def long_primary_text(plan):
    plan["creative"]["primary_text"] = "x" * 501


@pytest.mark.parametrize(
    ("edit", "field"),
    [
        (long_headline, "creative.headlines.0"),
        (split_not_adding_up, "plan"),
        (unsupported_country, "geo"),
        (long_primary_text, "creative.primary_text"),
    ],
)
def test_an_invalid_edited_plan_is_rejected_and_nothing_is_created(client, edit, field):
    plan = generated_plan(client)
    edit(plan)

    response = client.post("/api/campaigns", json=plan)

    assert response.status_code == 422
    assert [e["field"] for e in response.json()["detail"]] == [field]
    assert len(dashboard(client)) == 20


def three_decimal_budget(plan):
    plan["daily_budget"] = 100.001


def missing_creative(plan):
    del plan["creative"]


def too_many_keywords(plan):
    plan["keywords"] = ["shoes"] * 51


def unchanged(plan):
    pass


@pytest.mark.parametrize(
    ("params", "edit"),
    [
        ({"simulate_failure": "sometimes"}, unchanged),
        ({}, three_decimal_budget),
        ({}, missing_creative),
        ({}, too_many_keywords),
    ],
)
def test_malformed_requests_are_rejected(client, params, edit):
    plan = generated_plan(client)
    edit(plan)
    assert client.post("/api/campaigns", params=params, json=plan).status_code == 422
