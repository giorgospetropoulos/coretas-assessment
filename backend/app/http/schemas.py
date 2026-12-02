"""Response models. Money leaves the API as decimal amounts (2 decimals), not cents."""

from datetime import date

from pydantic import BaseModel

from app.domain.models import CampaignStatus, CampaignType, Platform
from app.domain.money import cents_to_decimal
from app.domain.services.fx_service import FxSource
from app.domain.services.insights_service import Insight, InsightRule
from app.domain.services.reporting_service import CampaignReport, CampaignSummary, ReportTotals


def _amount(cents: int) -> float:
    # Exact 2-decimal value (e.g. 3524.31), serialized as a JSON number.
    return float(cents_to_decimal(cents))


class CampaignOut(BaseModel):
    """One dashboard row: the unified schema without `date`, summed over the range."""

    platform: Platform
    campaign_id: str
    campaign_name: str
    campaign_type: CampaignType
    status: CampaignStatus
    spend: float
    impressions: int
    clicks: int
    ctr: float
    conversions: float
    conversion_value: float | None
    currency: str

    @classmethod
    def from_summary(cls, summary: CampaignSummary) -> "CampaignOut":
        return cls(
            platform=summary.platform,
            campaign_id=summary.campaign_id,
            campaign_name=summary.campaign_name,
            campaign_type=summary.campaign_type,
            status=summary.status,
            spend=_amount(summary.spend),
            impressions=summary.impressions,
            clicks=summary.clicks,
            ctr=summary.ctr,
            conversions=summary.conversions,
            conversion_value=(
                None if summary.conversion_value is None else _amount(summary.conversion_value)
            ),
            currency=summary.currency,
        )


class TotalsOut(BaseModel):
    spend: float
    impressions: int
    clicks: int
    ctr: float
    conversion_value: float
    currency: str

    @classmethod
    def from_totals(cls, totals: ReportTotals) -> "TotalsOut":
        return cls(
            spend=_amount(totals.spend),
            impressions=totals.impressions,
            clicks=totals.clicks,
            ctr=totals.ctr,
            conversion_value=_amount(totals.conversion_value),
            currency=totals.currency,
        )


class CampaignReportOut(BaseModel):
    start: date
    end: date
    currency: str
    fx_source: FxSource
    campaigns: list[CampaignOut]
    totals: TotalsOut

    @classmethod
    def from_report(cls, report: CampaignReport) -> "CampaignReportOut":
        return cls(
            start=report.start,
            end=report.end,
            currency=report.currency,
            fx_source=report.fx_source,
            campaigns=[CampaignOut.from_summary(c) for c in report.campaigns],
            totals=TotalsOut.from_totals(report.totals),
        )


class InsightOut(BaseModel):
    rule: InsightRule
    platform: Platform
    campaign_id: str
    campaign_name: str
    issue: str
    suggestion: str
    reason: str

    @classmethod
    def from_insight(cls, insight: Insight) -> "InsightOut":
        return cls(
            rule=insight.rule,
            platform=insight.platform,
            campaign_id=insight.campaign_id,
            campaign_name=insight.campaign_name,
            issue=insight.issue,
            suggestion=insight.suggestion,
            reason=insight.reason,
        )


class InsightsOut(BaseModel):
    start: date
    end: date
    currency: str
    fx_source: FxSource
    insights: list[InsightOut]

    @classmethod
    def from_report(cls, report: CampaignReport, insights: list[Insight]) -> "InsightsOut":
        return cls(
            start=report.start,
            end=report.end,
            currency=report.currency,
            fx_source=report.fx_source,
            insights=[InsightOut.from_insight(i) for i in insights],
        )
