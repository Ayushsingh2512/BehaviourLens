FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
ENV PATH="/app/.venv/bin:$PATH"
COPY *.py alembic.ini ./
COPY migrations migrations
COPY live_eval live_eval
COPY config/live-matrix.json config/live-matrix.json
USER 10001
CMD ["uvicorn","api:app","--host","0.0.0.0"]


