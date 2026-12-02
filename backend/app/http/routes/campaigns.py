from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.config import Settings, get_settings
from app.domain.models import CampaignType, Platform
from app.domain.services.creation_service import (
    FailureSetting,
    create_campaigns,
    failure_targets,
)
from app.domain.services.fx_service import FxService
from app.domain.services.reporting_service import load_campaign_report
from app.http.dependencies import (
    ReportQuery,
    get_fx_service,
    get_metrics_repository,
    get_report_query,
    get_today,
)
from app.http.schemas.campaigns import CampaignReportOut
from app.http.schemas.creation import CreationResponse
from app.http.schemas.plans import MediaPlanBody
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


@router.post("/campaigns", response_model=CreationResponse, status_code=status.HTTP_201_CREATED)
def create_campaigns_from_plan(
    plan: MediaPlanBody,
    repository: Annotated[MetricsRepository, Depends(get_metrics_repository)],
    settings: Annotated[Settings, Depends(get_settings)],
    today: Annotated[date, Depends(get_today)],
    simulate_failure: Annotated[
        FailureSetting | None,
        Query(description="Make a platform fail on purpose. Default: SIMULATE_FAILURE."),
    ] = None,
) -> CreationResponse:
    """Create the plan's campaign on Google and on Meta (mocked).

    The plan is validated again, since it may have been edited in the preview. A platform
    that fails is reported in the body with status `failed`; the request itself succeeds.
    """
    result = create_campaigns(
        plan.to_domain(),
        repository,
        fail_on=failure_targets(simulate_failure or settings.simulate_failure),
        today=today,
    )
    return CreationResponse.from_result(result)
