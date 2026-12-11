FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY --from=ghcr.io/astral-sh/uv:0.7 /uv /uvx /bin/

WORKDIR /app
COPY apps/worker/pyproject.toml ./pyproject.toml
COPY apps/worker/worker ./worker
RUN uv sync --no-dev

# Default command drains the durable outbox forever. Override for ingestion or
# agent workers (same image): e.g. python -m worker.ingestion.cur_ingest ...
CMD ["/app/.venv/bin/python", "-m", "worker.relay", "--loop", "--interval", "2"]
