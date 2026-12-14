# 06 — Security, Configuration, and Operations

## Environment variables
Create `.env.example` with placeholders only. Never commit `.env`.
Suggested variables:
```dotenv
APP_ENV=development
APP_NAME=The Research Desk
WEB_ORIGIN=http://localhost:3000
API_BASE_URL=http://localhost:8000
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/research_desk
RESEARCH_PROVIDER_MODE=mock
LLM_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=
MARKET_DATA_API_KEY=
NEWS_API_KEY=
MACRO_DATA_API_KEY=
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:3000
RUN_TIMEOUT_SECONDS=240
AGENT_MAX_RETRIES=1
# Optional Macro Separation settings (defaults shown; safe for Render/Vercel):
# MACRO_PROMPT_VERSION=2.0
# MACRO_REGIME_INFERENCE_ENABLED=true
# MACRO_MIN_INDICATORS_FOR_REGIME=2
# MACRO_STALE_DAYS_THRESHOLD=45
```
Do not add actual keys, example-looking valid keys, or frontend `NEXT_PUBLIC_` variables for secrets. Web may expose only non-secret feature flags.

## Git requirements
- Initialize Git at repository root.
- Add `.gitignore` before creating local env files.
- Ignore `.env`, `.env.*`, but explicitly allow `.env.example`.
- Ignore `.venv/`, `node_modules/`, `.next/`, `dist/`, `build/`, `__pycache__/`, `.pytest_cache/`, coverage, local DB files, logs, OS/editor files.
- Create an initial commit only if Git identity is configured; otherwise document how to set it.
- Ask for the Git remote URL if none is provided. Do not guess GitHub account/repository or push without a confirmed remote.
- Never commit secrets or generated local data.

## Security controls
- Validate and sanitize inputs; enforce length limits.
- Keep all provider calls server-side.
- Redact secret-like values and authorization headers from logs.
- Use HTTPS in production; strict CORS; secure headers.
- Add rate limiting before public deployment.
- Implement authentication/authorization before exposing private reports publicly. Local MVP can run in single-user development mode, with a clear warning.
- Avoid storing full copyrighted article text; store metadata and short excerpts only where permitted.
- Treat provider content as untrusted input; prompt-injection resistant agent instructions; no arbitrary tool execution.
- No shell, file, or external action tools exposed to agents.
- Do not log prompts containing secrets or private user data.

## Operational requirements
- Health/readiness endpoints.
- Structured JSON logs with correlation/run IDs.
- Timeouts and bounded retries with jitter.
- Database migrations and seed command.
- Startup validation that mock mode works without keys.
- Live mode fails closed with actionable missing-configuration messages.
- `docs/KNOWN_LIMITATIONS.md` and `docs/BUILD_LOG.md` updated.
