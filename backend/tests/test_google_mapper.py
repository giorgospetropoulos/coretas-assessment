import json

from app.domain.services.mapping.google_mapper import FINAL_URL, map_to_google
from tests.factories import media_plan


def operations(body, kind):
    """The `create` payloads of every operation of one kind, in order."""
    return [op[kind]["create"] for op in body["mutateOperations"] if kind in op]


def test_budget_is_googles_share_in_micros():
    [budget] = operations(map_to_google(media_plan(daily_budget=10000)), "campaignBudgetOperation")

    assert budget["amountMicros"] == "60000000"  # 60% of 100.00
    assert budget["deliveryMethod"] == "STANDARD"


def test_campaign_is_paused_performance_max_with_the_plan_name():
    [campaign] = operations(map_to_google(media_plan()), "campaignOperation")

    assert campaign["advertisingChannelType"] == "PERFORMANCE_MAX"
    assert campaign["status"] == "PAUSED"
    assert campaign["name"] == "Coretas | Sales | Running Shoes, Sports Bags | GR"


def test_sales_maximizes_conversion_value():
    [campaign] = operations(map_to_google(media_plan(objective="sales")), "campaignOperation")

    assert campaign["maximizeConversionValue"] == {}
    assert "maximizeConversions" not in campaign


def test_leads_maximize_conversions():
    [campaign] = operations(map_to_google(media_plan(objective="leads")), "campaignOperation")

    assert campaign["maximizeConversions"] == {}
    assert "maximizeConversionValue" not in campaign


def test_country_targeting_uses_google_location_ids():
    gr = operations(map_to_google(media_plan()), "campaignCriterionOperation")
    cy = operations(map_to_google(media_plan(country="CY")), "campaignCriterionOperation")

    assert [c["location"]["geoTargetConstant"] for c in gr] == ["geoTargetConstants/2300"]
    assert [c["location"]["geoTargetConstant"] for c in cy] == ["geoTargetConstants/2196"]


def test_one_asset_group_with_placeholder_final_url():
    [group] = operations(map_to_google(media_plan()), "assetGroupOperation")

    assert group["finalUrls"] == [FINAL_URL]
    assert group["status"] == "ENABLED"


def test_every_headline_and_description_is_an_asset_in_the_group():
    plan = media_plan()
    body = map_to_google(plan)
    text_by_asset = {
        a["resourceName"]: a["textAsset"]["text"] for a in operations(body, "assetOperation")
    }
    links = operations(body, "assetGroupAssetOperation")

    headlines = [text_by_asset[link["asset"]] for link in links if link["fieldType"] == "HEADLINE"]
    descriptions = [
        text_by_asset[link["asset"]] for link in links if link["fieldType"] == "DESCRIPTION"
    ]
    assert headlines == plan.creative.headlines
    assert descriptions == plan.creative.descriptions


def test_keywords_become_search_themes():
    plan = media_plan()
    signals = operations(map_to_google(plan), "assetGroupSignalOperation")

    assert [s["searchTheme"]["text"] for s in signals] == plan.keywords


def test_operations_reference_each_other_by_temporary_resource_names():
    body = map_to_google(media_plan())
    [budget] = operations(body, "campaignBudgetOperation")
    [campaign] = operations(body, "campaignOperation")
    [group] = operations(body, "assetGroupOperation")
    created_names = [
        op["create"]["resourceName"]
        for operation in body["mutateOperations"]
        for op in operation.values()
        if "resourceName" in op["create"]
    ]

    assert len(created_names) == len(set(created_names))  # temporary IDs are unique
    assert campaign["campaignBudget"] == budget["resourceName"]
    assert all(
        c["campaign"] == campaign["resourceName"]
        for c in operations(body, "campaignCriterionOperation")
    )
    assert group["campaign"] == campaign["resourceName"]
    assert all(
        link["assetGroup"] == group["resourceName"] and link["asset"] in created_names
        for link in operations(body, "assetGroupAssetOperation")
    )


def test_output_is_json_and_the_plan_is_unchanged():
    plan = media_plan()
    before = plan.model_dump()

    json.dumps(map_to_google(plan))

    assert plan.model_dump() == before
