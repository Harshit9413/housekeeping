# Shared by the api and worker services (different commands in docker-compose.yml).
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY api api
COPY worker worker
COPY db db
ENV PATH=/app/.venv/bin:$PATH
RUN useradd --create-home --uid 10001 app && mkdir -p /data/photos && chown app /data/photos
USER app
