# Backend API image. Build from the repository root (it needs data/ next to backend/):
#   docker build -f backend/Dockerfile -t coretas-backend .
FROM python:3.11-slim

# Same uv version as local development.
COPY --from=ghcr.io/astral-sh/uv:0.13.12 /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app/backend

# Dependencies first (cached layer): exactly the locked runtime packages, no test tools.
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --frozen --no-dev --no-install-project

# Application code and the provided data files.
COPY backend/app ./app
COPY data /app/data

# Run as a non-root user; /app/var holds the SQLite file (re-created on every start).
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /app/var \
    && chown app:app /app/var
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
