"""Turn domain errors into HTTP responses."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.domain.plan import PlanValidationError


async def _plan_validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, PlanValidationError)
    # Same status and "detail" list shape as FastAPI's own request validation errors.
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": exc.errors}
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(PlanValidationError, _plan_validation_error)
