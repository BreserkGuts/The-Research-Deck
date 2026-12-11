# Stage 02 — FastAPI Backend Foundation

## Tasks
1. Build `apps/api` using FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL driver, LangGraph, and test tooling.
2. Use a clear `app/` package with `api/v1`, `core`, `db`, `domain`, `orchestration`, `providers`, `repositories`, `schemas`, and `services`.
3. Implement settings via environment variables with safe defaults: `RESEARCH_PROVIDER_MODE=mock`; no secrets required.
4. Add `/api/v1/health`, `/api/v1/ready`, and `/api/v1/config/status`. Config status must reveal enabled/disabled providers only, never secret values.
5. Add structured logging, request IDs, CORS allowlist, consistent error model, and secret redaction.
6. Add SQLAlchemy models and first Alembic migration for entities in `docs/04-data-model-and-api.md`.
7. Add database session dependency and repository pattern. Do not put business logic in routers.
8. Add deterministic seed script for demo data, with `is_demo=true`.
9. Add tests for health/readiness, settings, validation, and DB connectivity. Use test database or SQLite only if model compatibility is maintained; document any difference.
10. Generate OpenAPI JSON snapshot into `contracts/openapi.json`.

## Acceptance gate
- API starts without API keys.
- Health and config endpoints respond correctly.
- Alembic upgrade succeeds against local PostgreSQL.
- No credentials leak in logs or API responses.
- Lint and tests pass; build log updated.
