FROM python:3.11-slim AS base

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

RUN apt-get update && apt-get install -y --no-install-recommends gcc build-essential && rm -rf /var/lib/apt/lists/*

COPY signal-processor/pyproject.toml signal-processor/uv.lock ./signal-processor/
COPY shared/pyproject.toml ./shared/
COPY web-extractor/pyproject.toml web-extractor/README.md ./web-extractor/
COPY web-extractor/src ./web-extractor/src

RUN cd signal-processor && uv sync --frozen --no-dev
RUN cd signal-processor && uv run playwright install --with-deps chromium

COPY shared/src ./shared/src
COPY signal-processor/src ./signal-processor/src
COPY signal-processor/prompts ./signal-processor/prompts

# --- API target ---
FROM base AS api
CMD ["uv", "run", "--directory", "signal-processor", "uvicorn", "src.api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

# --- Worker target ---
FROM base AS worker
CMD ["uv", "run", "--directory", "signal-processor", "python", "-m", "src.worker.main"]
