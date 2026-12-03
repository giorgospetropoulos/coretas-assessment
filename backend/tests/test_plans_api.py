"""POST /api/plans."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

BRIEF_EXAMPLE = {
    "objective": "sales",
    "daily_budget": 100,
    "product_categories": ["running shoes", "sports bags"],
}


@pytest.fixture(scope="module")
def client():
    with TestClient(create_app()) as client:
        yield client


def post_plan(client, **overrides):
    return client.post("/api/plans", json={**BRIEF_EXAMPLE, **overrides})


def test_brief_example_gives_a_valid_plan(client):
    response = post_plan(client)

    assert response.status_code == 200, response.text
    body = response.json()
    plan = body["plan"]
    assert body["source"] == "rules"
    assert set(plan) == {
        "objective",
        "daily_budget",
        "geo",
        "product_categories",
        "budget_split",
        "creative",
        "keywords",
    }
    assert plan["daily_budget"] == 100
    assert plan["geo"] == ["GR"]
    assert plan["budget_split"] == {"google": 60, "meta": 40}
    assert 3 <= len(plan["creative"]["headlines"]) <= 5
    assert all(len(h) <= 30 for h in plan["creative"]["headlines"])
    assert len(plan["creative"]["descriptions"]) == 2
    assert plan["keywords"]


def test_amounts_are_decimal_numbers_that_add_up(client):
    plan = post_plan(client, daily_budget=99.99).json()["plan"]

    assert plan["daily_budget"] == 99.99
    assert plan["budget_split"] == {"google": 59.99, "meta": 40.0}


def test_leads_default_to_an_even_split(client):
    plan = post_plan(client, objective="leads").json()["plan"]
    assert plan["budget_split"] == {"google": 50, "meta": 50}


def test_google_share_sets_the_split(client):
    plan = post_plan(client, google_share=70).json()["plan"]
    assert plan["budget_split"] == {"google": 70, "meta": 30}


def test_country_is_uppercased(client):
    assert post_plan(client, country="cy").json()["plan"]["geo"] == ["CY"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"daily_budget": 0},
        {"daily_budget": -10},
        {"daily_budget": 10.005},
        {"objective": "awareness"},
        {"product_categories": []},
        {"product_categories": ["  "]},
        {"country": "Greece"},
        {"google_share": 0},
        {"google_share": 100},
        {"google_share": 150},
        {"unexpected": True},
    ],
)
def test_invalid_requests_are_rejected(client, overrides):
    assert post_plan(client, **overrides).status_code == 422


def test_unsupported_country_explains_the_problem(client):
    response = post_plan(client, country="XX")

    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert error["field"] == "country"
    assert error["message"].startswith("Unsupported country 'XX'; supported: CY")


def test_budget_too_small_to_split_explains_the_problem(client):
    response = post_plan(client, daily_budget=0.01)

    assert response.status_code == 422
    assert "leaves a platform with nothing" in response.json()["detail"][0]["message"]


def test_a_long_category_name_is_rejected_with_its_field(client):
    response = post_plan(client, product_categories=["running shoes", "x" * 60])

    assert response.status_code == 422
    [error] = response.json()["detail"]
    assert error["field"] == "product_categories.1"
    assert "at most 50 characters" in error["message"]


def test_an_oversized_request_is_rejected_before_any_work(client):
    assert post_plan(client, product_categories=["shoes"] * 51).status_code == 422
    assert post_plan(client, product_categories=["x" * 1001]).status_code == 422
