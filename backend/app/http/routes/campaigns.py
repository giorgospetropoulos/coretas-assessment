from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.domain.models import CampaignType, Platform
from app.domain.services.fx_service import FxService
from app.domain.services.reporting_service import load_campaign_report
from app.http.dependencies import (
    ReportQuery,
    get_fx_service,
    get_metrics_repository,
    get_report_query,
)
from app.http.schemas.campaigns import CampaignReportOut
from app.repositories.metrics_repository import MetricsRepository

router = APIRouter(prefix="/api", tags=["campaigns"])


@router.get("/campaigns", response_model=CampaignReportOut)
def list_campaigns(
    query: Annotated[ReportQuery, Depends(get_report_query)],
    repository: Annotated[MetricsRepository, Depends(get_metrics_repository)],
    fx: Annotated[FxService, Depends(get_fx_service)],
    platform: Annotated[Platform | None, Query()] = None,
    campaign_type: Annotated[CampaignType | None, Query()] = None,
) -> CampaignReportOut:
    """Every campaign with its totals over the date range, plus a totals row."""
    report = load_campaign_report(
        repository,
        start=query.start,
        end=query.end,
        currency=query.currency,
        fx=fx,
        platform=platform,
        campaign_type=campaign_type,
    )
    return CampaignReportOut.from_report(report)
