"""GET /api/insights: problems found in the report, with a suggested action each."""

from datetime import date

from pydantic import BaseModel

from app.domain.models import Platform
from app.domain.services.fx_service import FxSource
from app.domain.services.insights_service import Insight, InsightRule
from app.domain.services.reporting_service import CampaignReport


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
