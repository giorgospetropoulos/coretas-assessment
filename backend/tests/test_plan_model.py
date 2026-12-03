"""Media plan schema validation."""

import pytest

from app.domain.plan import (
    PlanValidationError,
    campaign_name,
    parse_media_plan,
    parse_plan_input,
)


def plan_data(**overrides):
    data = {
        "objective": "sales",
        "daily_budget": 10000,
        "geo": ["GR"],
        "product_categories": ["running shoes", "sports bags"],
        "budget_split": {"google": 6000, "meta": 4000},
        "creative": {
            "headlines": ["Shop Running Shoes", "Sports Bags Deals", "Shop Online Today"],
            "descriptions": ["Great prices on running shoes.", "Order online today."],
            "primary_text": "Find the best running shoes.",
        },
        "keywords": ["running shoes", "buy running shoes"],
    }
    data.update(overrides)
    return data


def creative(**overrides):
    return {**plan_data()["creative"], **overrides}


def fields_in_error(data) -> list[str]:
    with pytest.raises(PlanValidationError) as info:
        parse_media_plan(data)
    return [e["field"] for e in info.value.errors]


def test_valid_plan_is_accepted():
    plan = parse_media_plan(plan_data())
    assert plan.budget_split.google + plan.budget_split.meta == plan.daily_budget


@pytest.mark.parametrize("count", [3, 5])
def test_three_to_five_headlines_are_accepted(count):
    parse_media_plan(
        plan_data(creative=creative(headlines=[f"Headline {i}" for i in range(count)]))
    )


@pytest.mark.parametrize("count", [2, 6])
def test_headline_count_outside_three_to_five_is_rejected(count):
    data = plan_data(creative=creative(headlines=[f"Headline {i}" for i in range(count)]))
    assert fields_in_error(data) == ["creative.headlines"]


def test_headline_over_30_characters_is_rejected():
    headlines = ["x" * 30, "ok", "x" * 31]
    assert fields_in_error(plan_data(creative=creative(headlines=headlines))) == [
        "creative.headlines.2"
    ]


@pytest.mark.parametrize("count", [1, 3])
def test_exactly_two_descriptions_are_required(count):
    data = plan_data(creative=creative(descriptions=["A description."] * count))
    assert fields_in_error(data) == ["creative.descriptions"]


def test_description_over_90_characters_is_rejected():
    data = plan_data(creative=creative(descriptions=["x" * 90, "x" * 91]))
    assert fields_in_error(data) == ["creative.descriptions.1"]


def test_budget_split_must_add_up_to_daily_budget():
    with pytest.raises(PlanValidationError, match="must add up to daily_budget"):
        parse_media_plan(plan_data(budget_split={"google": 6000, "meta": 3999}))


def test_each_platform_needs_some_budget():
    data = plan_data(budget_split={"google": 10000, "meta": 0})
    assert fields_in_error(data) == ["budget_split.meta"]


def test_unsupported_country_is_rejected_with_the_supported_list():
    with pytest.raises(PlanValidationError, match="Unsupported country 'XX'; supported: CY"):
        parse_media_plan(plan_data(geo=["XX"]))


@pytest.mark.parametrize("field", ["product_categories", "keywords", "geo"])
def test_empty_lists_are_rejected(field):
    assert fields_in_error(plan_data(**{field: []})) == [field]


def test_unknown_fields_are_rejected():
    assert fields_in_error(plan_data(extra="nope")) == ["extra"]


def test_plan_input_normalizes_country_and_categories():
    plan_input = parse_plan_input(
        {
            "objective": "leads",
            "daily_budget": 5000,
            "product_categories": [" Running Shoes ", "running shoes", "bags"],
            "country": "gr",
        }
    )
    assert plan_input.country == "GR"
    assert plan_input.product_categories == ["Running Shoes", "bags"]
    assert plan_input.google_share is None


@pytest.mark.parametrize("share", [0, 100])
def test_google_share_must_leave_budget_for_both_platforms(share):
    with pytest.raises(PlanValidationError) as info:
        parse_plan_input(
            {
                "objective": "sales",
                "daily_budget": 5000,
                "product_categories": ["a"],
                "google_share": share,
            }
        )
    assert [e["field"] for e in info.value.errors] == ["google_share"]


def test_campaign_name_is_readable():
    assert campaign_name(parse_media_plan(plan_data())) == (
        "Coretas | Sales | Running Shoes, Sports Bags | GR"
    )


def test_long_campaign_name_is_truncated():
    plan = parse_media_plan(plan_data(product_categories=["very long category name"] * 10))
    name = campaign_name(plan)
    assert len(name) == 120
    assert name.endswith("…")


def test_category_names_are_limited_to_50_characters():
    assert parse_media_plan(plan_data(product_categories=["x" * 50]))
    assert fields_in_error(plan_data(product_categories=["ok", "x" * 51])) == [
        "product_categories.1"
    ]


def test_primary_text_is_limited_to_500_characters():
    assert parse_media_plan(plan_data(creative=creative(primary_text="x" * 500)))
    assert fields_in_error(plan_data(creative=creative(primary_text="x" * 501))) == [
        "creative.primary_text"
    ]


def test_plan_input_rejects_a_long_category_name():
    with pytest.raises(PlanValidationError) as info:
        parse_plan_input(
            {"objective": "sales", "daily_budget": 5000, "product_categories": ["x" * 51]}
        )
    assert [e["field"] for e in info.value.errors] == ["product_categories.0"]
