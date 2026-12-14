# Decision Log

| Date | Decision | Rationale | Alternatives considered | Owner |
|---|---|---|---|---|
| 2026-12-10 | Modular monolith with Next.js + FastAPI processes | Preserves Python LangGraph boundary while avoiding agent microservices | Single Node backend; distributed microservices | Product spec |
| 2026-12-10 | Mock-first provider adapters | Build and verify foundation before API keys exist | Block implementation on credentials | Product spec |
| 2026-12-11 | Cross-database SQLAlchemy `Uuid` and `JSON` column types | Enables identical ORM & Alembic migrations on both PostgreSQL 16 (production/Docker) and SQLite (zero-setup local dev and automated tests) | PostgreSQL-only `UUID`/`JSONB` types requiring running Postgres for unit tests | Engineering |
| 2026-12-11 | Dedicated `dispatch_specialists` LangGraph fan-out node | Cleanly routes conditional ticker-resolution checks into parallel specialist branches across LangGraph versions without list path-map issues | Conditional edge returning list of target nodes directly | Engineering |
| 2026-12-11 | System/editorial CSS font stack without build-time Google Fonts fetch | Ensures `next build` succeeds reliably offline and in restricted CI/sandbox environments while preserving Inter + Source Serif 4 typography | `next/font/google` build-time network download | Engineering |
| 2026-12-14 | Two-stage macro branch (`macroeconomic_context -> macro_regime_inference`) + `AgentExecution.output_json` storage for `macro_analysis` | Enforces strict observed-vs-inferred separation via LangGraph reducers/join barriers and deterministic fallback without breaking existing DB schemas or Render/Vercel deployments | Altering SQL columns with mandatory migrations or coupling regime inference inside raw provider fetchers | Engineering |
