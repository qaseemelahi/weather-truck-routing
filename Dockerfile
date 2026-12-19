FROM node:24-slim AS frontend
WORKDIR /frontend
RUN corepack enable
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

FROM python:3.12-slim AS backend
COPY --from=ghcr.io/astral-sh/uv:0.12.2 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev
COPY --from=frontend /frontend/dist static
# Django's gzip middleware never sees the files WhiteNoise serves, so they are compressed here.
RUN .venv/bin/python -m whitenoise.compress static

FROM python:3.12-slim
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIR=/app/static \
    CACHE_DIR=/var/cache/weather-truck-routing
# Owned by the app user here, so a new volume mounted on it starts out writable.
RUN useradd --uid 10001 app \
    && mkdir "$CACHE_DIR" \
    && chown app "$CACHE_DIR"
WORKDIR /app
COPY --from=backend /app/.venv .venv
COPY --from=backend /app/static static
COPY backend/gunicorn.conf.py ./
COPY backend/config config
COPY backend/routing routing
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --start-interval=2s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"]
CMD ["gunicorn"]
