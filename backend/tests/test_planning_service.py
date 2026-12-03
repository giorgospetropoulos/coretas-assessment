"""Rule-based plan generation."""

import pytest

from app.domain.plan import (
    DESCRIPTION_MAX_LENGTH,
    HEADLINE_MAX_LENGTH,
    PlanValidationError,
    parse_media_plan,
    parse_plan_input,
)
from app.domain.services.planning_service import generate_plan, split_budget


def make_plan(**overrides):
    data = {
        "objective": "sales",
        "daily_budget": 10000,
        "product_categories": ["running shoes", "sports bags"],
    }
    data.update(overrides)
    return generate_plan(parse_plan_input(data))


def test_sales_plan_matches_the_brief_example():
    plan = make_plan()

    assert plan.objective == "sales"
    assert plan.geo == ["GR"]
    assert plan.product_categories == ["running shoes", "sports bags"]
    assert (plan.budget_split.google, plan.budget_split.meta) == (6000, 4000)
    assert plan.creative.headlines == [
        "Shop Running Shoes",
        "Shop Sports Bags",
        "Running Shoes Deals",
        "Sports Bags Deals",
        "New Running Shoes In Stock",
    ]
    assert len(plan.creative.descriptions) == 2
    assert "running shoes and sports bags" in plan.creative.primary_text
    assert plan.keywords[:4] == [
        "running shoes",
        "buy running shoes",
        "running shoes online",
        "best running shoes",
    ]


def test_leads_plan_defaults_to_an_even_split():
    plan = make_plan(objective="leads")
    assert (plan.budget_split.google, plan.budget_split.meta) == (5000, 5000)
    assert plan.creative.headlines[0] == "Get Running Shoes Offers"


@pytest.mark.parametrize("objective", ["sales", "leads"])
def test_user_share_overrides_the_default(objective):
    plan = make_plan(objective=objective, google_share=75)
    assert (plan.budget_split.google, plan.budget_split.meta) == (7500, 2500)


def test_awkward_budget_still_adds_up_exactly():
    plan = make_plan(daily_budget=9999)  # 99.99
    assert (plan.budget_split.google, plan.budget_split.meta) == (5999, 4000)


def test_split_rounds_half_up_to_whole_cents():
    split = split_budget(5, 50)  # 2.5 cents -> 3
    assert (split.google, split.meta) == (3, 2)


def test_budget_too_small_for_both_platforms_is_rejected():
    with pytest.raises(PlanValidationError, match="leaves a platform with nothing"):
        make_plan(daily_budget=1)


def test_country_goes_into_geo():
    assert make_plan(country="cy").geo == ["CY"]


def test_long_categories_fall_back_to_generic_headlines_and_descriptions():
    long_category = "extremely long product category name for testing"
    plan = make_plan(product_categories=[long_category])

    assert 3 <= len(plan.creative.headlines) <= 5
    assert all(len(h) <= HEADLINE_MAX_LENGTH for h in plan.creative.headlines)
    assert "Shop Online Today" in plan.creative.headlines
    assert all(len(d) <= DESCRIPTION_MAX_LENGTH for d in plan.creative.descriptions)


def test_many_categories_keep_within_limits():
    categories = [f"category {i}" for i in range(10)]
    plan = make_plan(product_categories=categories)

    assert len(plan.creative.headlines) == 5
    assert len(plan.creative.descriptions) == 2
    assert len(plan.keywords) == 20
    assert len(set(plan.keywords)) == 20


def test_duplicate_keywords_are_removed():
    plan = make_plan(product_categories=["bags", "Bags"])
    assert plan.keywords == ["bags", "buy bags", "bags online", "best bags"]


@pytest.mark.parametrize("objective", ["sales", "leads"])
def test_generated_plan_always_passes_validation(objective):
    plan = make_plan(objective=objective)
    assert parse_media_plan(plan.model_dump()) == plan


def test_ten_long_categories_still_give_a_valid_plan_with_a_generic_primary_text():
    categories = [f"{i} " + "x" * 47 for i in range(10)]  # 10 categories of 50 characters
    plan = make_plan(product_categories=categories)

    assert parse_media_plan(plan.model_dump()) == plan
    assert plan.creative.primary_text == (
        "Find what you need for every day. Shop the collection online today."
    )
