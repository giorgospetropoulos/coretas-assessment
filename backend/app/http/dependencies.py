"""Request-scoped dependencies: build what a route needs from the app state."""

from collections.abc import Iterator
from datetime import date
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.domain.services.fx_service import FxService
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
