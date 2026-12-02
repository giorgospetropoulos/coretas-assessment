"""GET /api/campaigns: the dashboard report."""

from datetime import date

from pydantic import BaseModel

from app.domain.models import CampaignStatus, CampaignType, Platform
from app.domain.services.fx_service import FxSource
from app.domain.services.reporting_service import CampaignReport, CampaignSummary, ReportTotals
from app.http.schemas.money import amount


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
            spend=amount(summary.spend),
            impressions=summary.impressions,
            clicks=summary.clicks,
            ctr=summary.ctr,
            conversions=summary.conversions,
            conversion_value=(
                None if summary.conversion_value is None else amount(summary.conversion_value)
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
            spend=amount(totals.spend),
            impressions=totals.impressions,
            clicks=totals.clicks,
            ctr=totals.ctr,
            conversion_value=amount(totals.conversion_value),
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
