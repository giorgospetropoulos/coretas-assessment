"""Media plan -> Google Ads API request creating a Performance Max campaign.

Pure function. The body follows the Google Ads API `googleAds:mutate` request: a list of
operations created together, linked by temporary resource names (negative IDs). Amounts
are in micros (1 EUR = 1,000,000), sent as strings like the API's int64 fields.
"""

from typing import Any

from app.domain.money import cents_to_micros
from app.domain.plan import SUPPORTED_COUNTRIES, MediaPlan, campaign_name

# Placeholders: a real integration takes these from the connected Google Ads account.
CUSTOMER_ID = "1234567890"
FINAL_URL = "https://example.com"

BIDDING_STRATEGY = {
    # Sales: maximize revenue (conversion value). Leads have no value: maximize conversions.
    "sales": {"maximizeConversionValue": {}},
    "leads": {"maximizeConversions": {}},
}


def map_to_google(plan: MediaPlan) -> dict[str, Any]:
    customer = f"customers/{CUSTOMER_ID}"
    budget = f"{customer}/campaignBudgets/-1"
    campaign = f"{customer}/campaigns/-2"
    asset_group = f"{customer}/assetGroups/-3"
    name = campaign_name(plan)

    operations: list[dict[str, Any]] = [
        {
            "campaignBudgetOperation": {
                "create": {
                    "resourceName": budget,
                    "name": f"{name} | Budget",
                    "amountMicros": str(cents_to_micros(plan.budget_split.google)),
                    "deliveryMethod": "STANDARD",
                    "explicitlyShared": False,
                }
            }
        },
        {
            "campaignOperation": {
                "create": {
                    "resourceName": campaign,
                    "name": name,
                    "advertisingChannelType": "PERFORMANCE_MAX",
                    "status": "PAUSED",  # created paused so it can be reviewed before spending
                    "campaignBudget": budget,
                    **BIDDING_STRATEGY[plan.objective],
                }
            }
        },
        *(
            {
                "campaignCriterionOperation": {
                    "create": {
                        "campaign": campaign,
                        "location": {
                            "geoTargetConstant": (
                                f"geoTargetConstants/{SUPPORTED_COUNTRIES[country]}"
                            )
                        },
                    }
                }
            }
            for country in plan.geo
        ),
        {
            "assetGroupOperation": {
                "create": {
                    "resourceName": asset_group,
                    "name": f"{name} | Asset group",
                    "campaign": campaign,
                    "finalUrls": [FINAL_URL],
                    "status": "ENABLED",
                }
            }
        },
    ]

    # One text asset per headline and description, each linked to the asset group.
    next_id = -4
    for field_type, texts in (
        ("HEADLINE", plan.creative.headlines),
        ("DESCRIPTION", plan.creative.descriptions),
    ):
        for text in texts:
            asset = f"{customer}/assets/{next_id}"
            next_id -= 1
            operations.append(
                {"assetOperation": {"create": {"resourceName": asset, "textAsset": {"text": text}}}}
            )
            operations.append(
                {
                    "assetGroupAssetOperation": {
                        "create": {
                            "assetGroup": asset_group,
                            "asset": asset,
                            "fieldType": field_type,
                        }
                    }
                }
            )

    # Keywords become Performance Max search themes (signals), PMax has no keyword list.
    operations.extend(
        {
            "assetGroupSignalOperation": {
                "create": {"assetGroup": asset_group, "searchTheme": {"text": keyword}}
            }
        }
        for keyword in plan.keywords
    )

    return {"customerId": CUSTOMER_ID, "mutateOperations": operations}
