.PHONY: dev test lint typecheck py-test py-lint db-up migrate relay-once

dev:
	pnpm --filter @releasecostai/web dev

test:
	pnpm -r test

lint:
	pnpm -r lint

typecheck:
	pnpm -r typecheck

db-up:
	docker compose up -d postgres redis

migrate:
	cd apps/api && UV_CACHE_DIR=/tmp/uv-cache DATABASE_URL=$${DATABASE_URL:-postgresql://releasecostai:releasecostai@localhost:5433/releasecostai} uv run python ../../scripts/migrate.py

relay-once:
	cd apps/worker && UV_CACHE_DIR=/tmp/uv-cache APP_DATABASE_URL=$${APP_DATABASE_URL:-postgresql://releasecostai_app:releasecostai_app@localhost:5433/releasecostai} uv run python -m worker.relay --once

py-test:
	cd apps/api && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev pytest
	cd apps/worker && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev pytest

py-lint:
	cd apps/api && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev ruff check .
	cd apps/worker && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev ruff check .
