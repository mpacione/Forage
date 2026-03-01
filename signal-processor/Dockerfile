FROM python:3.11-slim AS base

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY signal-processor/pyproject.toml signal-processor/uv.lock ./signal-processor/
COPY shared/pyproject.toml ./shared/

RUN cd signal-processor && uv sync --frozen --no-dev

COPY shared/src ./shared/src
COPY signal-processor/src ./signal-processor/src
COPY signal-processor/prompts ./signal-processor/prompts

# --- API target ---
FROM base AS api
CMD ["uv", "run", "--directory", "signal-processor", "uvicorn", "src.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

# --- Worker target ---
FROM base AS worker
CMD ["uv", "run", "--directory", "signal-processor", "python", "-m", "src.worker.main"]
