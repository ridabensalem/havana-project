FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    RUFF_CACHE_DIR=/tmp/ruff \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH

RUN pip install --no-cache-dir uv==0.14.0 && useradd --create-home app

WORKDIR /app
COPY pyproject.toml uv.lock ./
# DEV=1 also installs the test and lint tools.
ARG DEV=0
RUN if [ "$DEV" = 1 ]; then uv sync --frozen --no-cache; else uv sync --frozen --no-cache --no-dev; fi

COPY . .
USER app
CMD ["./start-api.sh"]
