"""Media plan -> Meta Marketing API objects for one campaign, ad set and ad.

Pure function. The three objects are created in this order (each one references the
previous one by the ID the API returns). Budgets are in the account currency's minor units
(cents), as the Marketing API expects.
"""

from typing import Any

from app.domain.plan import MediaPlan, campaign_name

# Placeholders: a real integration takes these from the connected Meta ad account.
AD_ACCOUNT_ID = "act_1234567890"
PAGE_ID = "100000000000001"
PIXEL_ID = "200000000000002"
LEAD_FORM_ID = "300000000000003"
LINK_URL = "https://example.com"
IMAGE_URL = "https://example.com/placeholder.jpg"

# Broad targeting: country and adult age range only, no interests, so Meta finds the audience.
AGE_MIN, AGE_MAX = 18, 65

OBJECTIVE = {"sales": "OUTCOME_SALES", "leads": "OUTCOME_LEADS"}
OPTIMIZATION_GOAL = {"sales": "OFFSITE_CONVERSIONS", "leads": "LEAD_GENERATION"}


def map_to_meta(plan: MediaPlan) -> dict[str, Any]:
    name = campaign_name(plan)
    sales = plan.objective == "sales"

    promoted_object = (
        {"pixel_id": PIXEL_ID, "custom_event_type": "PURCHASE"} if sales else {"page_id": PAGE_ID}
    )
    call_to_action = (
        {"type": "SHOP_NOW"}
        if sales
        else {"type": "SIGN_UP", "value": {"lead_gen_form_id": LEAD_FORM_ID}}
    )

    return {
        "ad_account_id": AD_ACCOUNT_ID,
        "campaign": {
            "name": name,
            "objective": OBJECTIVE[plan.objective],
            "status": "PAUSED",  # created paused so it can be reviewed before spending
            "buying_type": "AUCTION",
            "special_ad_categories": [],
        },
        "ad_set": {
            "name": f"{name} | Ad set",
            "daily_budget": plan.budget_split.meta,  # minor units (cents)
            "billing_event": "IMPRESSIONS",
            "bid_strategy": "LOWEST_COST_WITHOUT_CAP",
            "optimization_goal": OPTIMIZATION_GOAL[plan.objective],
            "promoted_object": promoted_object,
            "targeting": {
                "geo_locations": {"countries": list(plan.geo)},
                "age_min": AGE_MIN,
                "age_max": AGE_MAX,
            },
            "status": "PAUSED",
        },
        "ad": {
            "name": f"{name} | Ad",
            "status": "PAUSED",
            "creative": {
                "name": f"{name} | Creative",
                "object_story_spec": {
                    "page_id": PAGE_ID,
                    "link_data": {
                        "message": plan.creative.primary_text,
                        "name": plan.creative.headlines[0],
                        "description": plan.creative.descriptions[0],
                        "link": LINK_URL,
                        "picture": IMAGE_URL,
                        "call_to_action": call_to_action,
                    },
                },
            },
        },
    }
