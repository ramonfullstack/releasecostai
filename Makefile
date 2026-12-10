.PHONY: dev test lint typecheck py-test py-lint

dev:
	pnpm --filter @releasecostai/web dev

test:
	pnpm -r test

lint:
	pnpm -r lint

typecheck:
	pnpm -r typecheck

py-test:
	cd apps/api && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev pytest
	cd apps/worker && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev pytest

py-lint:
	cd apps/api && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev ruff check .
	cd apps/worker && UV_CACHE_DIR=/tmp/uv-cache uv run --extra dev ruff check .
