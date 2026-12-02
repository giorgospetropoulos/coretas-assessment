"""FastAPI application factory and entrypoint (`uvicorn app.main:app`)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date

from fastapi import FastAPI

from app.config import get_settings
from app.domain.services.fx_service import RateSource, load_fx_service
from app.domain.services.seed_service import seed
from app.http.errors import register_error_handlers
from app.http.routes import campaigns, health, insights, plans
from app.integrations.frankfurter_client import FrankfurterClient
from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: wipe the database, load the data files and the FX rates.

    Shutdown: close database connections.
    """
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    reset_database(engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        report = seed(settings.data_dir, MetricsRepository(session))

    today = date.today()
    # Rates from the first day of data up to today (the default dashboard range ends today).
    app.state.fx = load_fx_service(
        app.state.rate_source,
        start=min(report.first_date or today, today),
        end=today,
        fallback_rate=settings.fx_fallback_usd_eur,
    )
    app.state.engine = engine
    app.state.session_factory = session_factory
    try:
        yield
    finally:
        engine.dispose()


def create_app(rate_source: RateSource | None = None) -> FastAPI:
    """Build the app. Tests pass a fake `rate_source` instead of the Frankfurter API."""
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = FastAPI(title="Coretas API", version="0.1.0", lifespan=lifespan)
    app.state.rate_source = rate_source or FrankfurterClient(settings.fx_api_url)
    app.include_router(health.router)
    app.include_router(campaigns.router)
    app.include_router(insights.router)
    app.include_router(plans.router)
    register_error_handlers(app)
    return app


app = create_app()
