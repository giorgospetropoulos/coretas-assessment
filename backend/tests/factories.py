"""Small builders for test data."""

from datetime import date

from app.domain.models import UnifiedRow
from app.domain.plan import MediaPlan, parse_plan_input
from app.domain.services.planning_service import generate_plan
from app.domain.services.reporting_service import CampaignReport, CampaignSummary, ReportTotals


def unified_row(**overrides) -> UnifiedRow:
    values = dict(
        platform="google",
        campaign_id="g1",
        campaign_name="PMax | Test",
        campaign_type="pmax",
        status="active",
        date=date(2026, 11, 23),
        spend=10000,
        impressions=1000,
        clicks=10,
        ctr=0.01,
        conversions=1.0,
        conversion_value=20000,
        currency="EUR",
    )
    values.update(overrides)
    return UnifiedRow(**values)


def campaign_summary(**overrides) -> CampaignSummary:
    values = dict(
        platform="google",
        campaign_id="g1",
        campaign_name="PMax | Test",
        campaign_type="pmax",
        status="active",
        spend=10000,
        impressions=1000,
        clicks=20,
        ctr=0.02,
        conversions=1.0,
        conversion_value=20000,
        currency="EUR",
    )
    values.update(overrides)
    values["ctr"] = values["clicks"] / values["impressions"] if values["impressions"] else 0.0
    return CampaignSummary(**values)


def campaign_report(
    campaigns: list[CampaignSummary],
    start: date = date(2026, 11, 23),
    end: date = date(2026, 11, 29),
    currency: str = "EUR",
) -> CampaignReport:
    """A report around the given campaigns (insights don't read the totals)."""
    return CampaignReport(
        start=start,
        end=end,
        currency=currency,
        fx_source="ecb",
        campaigns=campaigns,
        totals=ReportTotals(0, 0, 0, 0.0, 0, currency),
    )


def media_plan(**overrides) -> MediaPlan:
    """A generated (valid) media plan; overrides are planner inputs."""
    data = {
        "objective": "sales",
        "daily_budget": 10000,
        "product_categories": ["running shoes", "sports bags"],
    }
    data.update(overrides)
    return generate_plan(parse_plan_input(data))
