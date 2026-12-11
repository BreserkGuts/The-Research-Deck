.PHONY: help setup dev test lint format migrate seed clean
help:
	@echo "Targets: setup dev test lint format migrate seed clean"
setup:
	cd apps/web && pnpm install
	cd apps/api && uv sync
dev:
	@echo "Run API and web in separate terminals: see README.md"
test:
	cd apps/api && uv run pytest
	cd apps/web && pnpm test
lint:
	cd apps/api && uv run ruff check .
	cd apps/web && pnpm lint
format:
	cd apps/api && uv run ruff format .
	cd apps/web && pnpm format
migrate:
	cd apps/api && uv run alembic upgrade head
seed:
	cd apps/api && uv run python -m app.db.seed
clean:
	rm -rf apps/web/.next apps/web/node_modules apps/api/.venv
