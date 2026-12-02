from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.config import Currency, Settings, get_settings
from app.domain.models import CampaignType, Platform
from app.domain.services.fx_service import FxService
from app.domain.services.reporting_service import build_campaign_report, default_date_range
from app.http.dependencies import get_fx_service, get_metrics_repository, get_today
from app.http.schemas import CampaignReportOut
from app.repositories.metrics_repository import MetricsRepository

router = APIRouter(prefix="/api", tags=["campaigns"])


@router.get("/campaigns", response_model=CampaignReportOut)
def list_campaigns(
    repository: Annotated[MetricsRepository, Depends(get_metrics_repository)],
    fx: Annotated[FxService, Depends(get_fx_service)],
    settings: Annotated[Settings, Depends(get_settings)],
    today: Annotated[date, Depends(get_today)],
    start: Annotated[
        date | None, Query(description="First day (YYYY-MM-DD). Default: 6 days before end.")
    ] = None,
    end: Annotated[date | None, Query(description="Last day (YYYY-MM-DD). Default: today.")] = None,
    currency: Annotated[
        Currency | None, Query(description="Report currency. Default: DEFAULT_CURRENCY.")
    ] = None,
    platform: Annotated[Platform | None, Query()] = None,
    campaign_type: Annotated[CampaignType | None, Query()] = None,
) -> CampaignReportOut:
    """Every campaign with its totals over the date range, plus a totals row."""
    end = end or today
    start = start or default_date_range(end)[0]
    if start > end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"start ({start}) must be on or before end ({end})",
        )

    report = build_campaign_report(
        latest_rows=repository.fetch_latest_per_campaign(),
        rows_in_range=repository.fetch_rows_between(start, end),
        start=start,
        end=end,
        currency=currency or settings.default_currency,
        fx=fx,
        platform=platform,
        campaign_type=campaign_type,
    )
    return CampaignReportOut.from_report(report)
