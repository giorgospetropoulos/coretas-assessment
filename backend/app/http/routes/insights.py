from typing import Annotated

from fastapi import APIRouter, Depends

from app.domain.services.fx_service import FxService
from app.domain.services.insights_service import generate_insights
from app.domain.services.reporting_service import load_campaign_report
from app.http.dependencies import (
    ReportQuery,
    get_fx_service,
    get_metrics_repository,
    get_report_query,
)
from app.http.schemas.insights import InsightsOut
from app.repositories.metrics_repository import MetricsRepository

router = APIRouter(prefix="/api", tags=["insights"])


@router.get("/insights", response_model=InsightsOut)
def list_insights(
    query: Annotated[ReportQuery, Depends(get_report_query)],
    repository: Annotated[MetricsRepository, Depends(get_metrics_repository)],
    fx: Annotated[FxService, Depends(get_fx_service)],
) -> InsightsOut:
    """Problems found in the same report the dashboard shows, with a suggested action each.

    No platform or type filter: every rule compares a campaign with its whole platform.
    """
    report = load_campaign_report(
        repository, start=query.start, end=query.end, currency=query.currency, fx=fx
    )
    return InsightsOut.from_report(report, generate_insights(report))
