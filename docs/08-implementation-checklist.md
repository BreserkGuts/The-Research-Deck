# 08 — Implementation Checklist

## Repository and developer experience
- [ ] Git initialized; remote only when supplied
- [ ] `.gitignore` and `.env.example`
- [ ] Node/Python versions pinned
- [ ] Root setup/dev/test/lint commands
- [ ] Build log, decision log, known limitations maintained

## Backend
- [ ] FastAPI app and health/readiness
- [ ] Settings and secret redaction
- [ ] SQLAlchemy models and Alembic migrations
- [ ] Provider interfaces + mock fixtures
- [ ] LangGraph parallel workflow
- [ ] Evidence validation and normalization
- [ ] Synthesis and deterministic reliability
- [ ] REST endpoints + SSE replay
- [ ] Unit and integration tests

## Frontend
- [ ] Dashboard and new research form
- [ ] Progress pipeline and agent states
- [ ] Report and evidence inspection
- [ ] Reliability/methodology explanation
- [ ] History and Markdown export
- [ ] Responsive/accessibility states
- [ ] Component and E2E tests

## Before live keys
- [ ] Select actual market/news/macro providers
- [ ] Confirm provider terms, quotas, and data rights
- [ ] Add keys only to backend secret store / local ignored `.env`
- [ ] Add live adapter contract tests
- [ ] Validate timestamps, exchange coverage, and source quality
- [ ] Configure authentication, authorization, rate limiting
- [ ] Configure production database backups and observability
- [ ] Run evaluation set for synthesis and reliability
