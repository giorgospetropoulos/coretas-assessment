import json

from app.domain.services.mapping.meta_mapper import (
    IMAGE_URL,
    LEAD_FORM_ID,
    PAGE_ID,
    PIXEL_ID,
    map_to_meta,
)
from tests.factories import media_plan


def test_campaign_has_the_sales_objective_and_is_paused():
    campaign = map_to_meta(media_plan(objective="sales"))["campaign"]

    assert campaign["objective"] == "OUTCOME_SALES"
    assert campaign["status"] == "PAUSED"
    assert campaign["name"] == "Coretas | Sales | Running Shoes, Sports Bags | GR"


def test_ad_set_budget_is_metas_share_in_cents():
    ad_set = map_to_meta(media_plan(daily_budget=10000))["ad_set"]
    assert ad_set["daily_budget"] == 4000  # 40% of 100.00


def test_ad_set_targets_the_plans_country_broadly():
    targeting = map_to_meta(media_plan(country="DE"))["ad_set"]["targeting"]

    assert targeting == {"geo_locations": {"countries": ["DE"]}, "age_min": 18, "age_max": 65}


def test_sales_optimizes_for_purchases_on_the_pixel():
    ad_set = map_to_meta(media_plan(objective="sales"))["ad_set"]

    assert ad_set["optimization_goal"] == "OFFSITE_CONVERSIONS"
    assert ad_set["promoted_object"] == {"pixel_id": PIXEL_ID, "custom_event_type": "PURCHASE"}


def test_ad_uses_the_plans_creative_and_a_placeholder_image():
    plan = media_plan()
    ad = map_to_meta(plan)["ad"]
    link_data = ad["creative"]["object_story_spec"]["link_data"]

    assert ad["status"] == "PAUSED"
    assert ad["creative"]["object_story_spec"]["page_id"] == PAGE_ID
    assert link_data["message"] == plan.creative.primary_text
    assert link_data["name"] == plan.creative.headlines[0]
    assert link_data["description"] == plan.creative.descriptions[0]
    assert link_data["picture"] == IMAGE_URL
    assert link_data["call_to_action"] == {"type": "SHOP_NOW"}


def test_leads_use_the_leads_objective_and_a_lead_form():
    body = map_to_meta(media_plan(objective="leads"))
    link_data = body["ad"]["creative"]["object_story_spec"]["link_data"]

    assert body["campaign"]["objective"] == "OUTCOME_LEADS"
    assert body["ad_set"]["optimization_goal"] == "LEAD_GENERATION"
    assert body["ad_set"]["promoted_object"] == {"page_id": PAGE_ID}
    assert body["ad_set"]["daily_budget"] == 5000  # leads default 50/50
    assert link_data["call_to_action"] == {
        "type": "SIGN_UP",
        "value": {"lead_gen_form_id": LEAD_FORM_ID},
    }


def test_output_is_json_and_the_plan_is_unchanged():
    plan = media_plan()
    before = plan.model_dump()

    json.dumps(map_to_meta(plan))

    assert plan.model_dump() == before
