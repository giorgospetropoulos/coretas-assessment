"""Request-scoped dependencies: build what a route needs from the app state and query."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from typing import Annotated

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.config import Currency, Settings, get_settings
from app.domain.services.fx_service import FxService
from app.domain.services.reporting_service import default_date_range, last_data_date
from app.repositories.metrics_repository import MetricsRepository


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


def get_metrics_repository(
    session: Annotated[Session, Depends(get_session)],
) -> MetricsRepository:
    return MetricsRepository(session)


def get_fx_service(request: Request) -> FxService:
    return request.app.state.fx


def get_today() -> date:
    """A dependency, so tests can fix "today"."""
    return date.today()


@dataclass(frozen=True)
class ReportQuery:
    start: date
    end: date
    currency: Currency


def get_report_query(
    settings: Annotated[Settings, Depends(get_settings)],
    repository: Annotated[MetricsRepository, Depends(get_metrics_repository)],
    today: Annotated[date, Depends(get_today)],
    start: Annotated[
        date | None, Query(description="First day (YYYY-MM-DD). Default: 6 days before end.")
    ] = None,
    end: Annotated[
        date | None,
        Query(description="Last day (YYYY-MM-DD). Default: the last day with data."),
    ] = None,
    currency: Annotated[
        Currency | None, Query(description="Report currency. Default: DEFAULT_CURRENCY.")
    ] = None,
) -> ReportQuery:
    """Date range and currency shared by the dashboard and the insights endpoints."""
    end = end or last_data_date(repository, fallback=today)
    start = start or default_date_range(end)[0]
    if start > end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"start ({start}) must be on or before end ({end})",
        )
    return ReportQuery(start=start, end=end, currency=currency or settings.default_currency)
