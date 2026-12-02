"""FastAPI application factory and entrypoint (`uvicorn app.main:app`)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.domain.services.seed_service import seed
from app.http.routes import health
from app.repositories.db import create_db_engine, create_session_factory, reset_database
from app.repositories.metrics_repository import MetricsRepository


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Startup: wipe the database and load the data files. Shutdown: close connections."""
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    reset_database(engine)
    session_factory = create_session_factory(engine)
    with session_factory() as session:
        seed(settings.data_dir, MetricsRepository(session))

    app.state.engine = engine
    app.state.session_factory = session_factory
    try:
        yield
    finally:
        engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    app = FastAPI(title="Coretas API", version="0.1.0", lifespan=lifespan)
    app.include_router(health.router)
    return app


app = create_app()
