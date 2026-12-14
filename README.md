# The Research Desk

**Tagline:** Independent research · Verifiable evidence · Transparent analysis  
**Purpose:** A multi-agent investment research assistant that turns one US equity research question into a sourced, explainable research brief with a separate deterministic evidence reliability score.

> **Educational Boundary:** The Research Desk is built for students, aspiring investors, and financial learners to inspect structured evidence. It does **not** provide personalized financial advice, buy/sell recommendations, or return guarantees.

---

## Architecture (Modular Monolith)

- **`apps/web`** — Next.js 15 (App Router, React 19, TypeScript, Tailwind CSS, Recharts)
- **`apps/api`** — FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, LangGraph parallel orchestrator, deterministic reliability engine, SSE event stream
- **`contracts/`** — JSON schemas, proposed reliability weights (`30/20/20/15/15`), and OpenAPI snapshot (`contracts/openapi.json`)
- **`docs/` & `diagrams/`** — Architecture specifications, Mermaid diagrams, decision log, build log, and known limitations

### Research Pipeline
1. **Resolve company** (`DEMO`, `AAPL`, `MSFT`, `NVDA`, or any valid US ticker in mock mode)
2. **Parallel specialist fan-out** via LangGraph:
   - **Market Intelligence** (financials, ratios, plain-language metric notes)
   - **News & Sentiment** (catalysts, documented sentiment rubric, syndication deduplication)
   - **Macroeconomic Context** (US policy rates, inflation, growth; strictly separates factual observed indicators from inferred market regime under Macro Prompt `v2.0`)
3. **Validate & normalize evidence** (URL/timestamp validation, staleness flagging, origin deduplication)
4. **Research synthesis** (executes only after specialist branches complete/fail; produces outlook, bull/base/bear considerations, disagreements, caveats)
5. **Deterministic reliability scoring** (non-LLM Python engine scoring 5 weighted dimensions)

---

## Quickstart (Mock Mode — Zero API Keys Required)

### Prerequisites
- **Node.js** 22+ (tested on `25.5.0`) & **pnpm** 10+
- **Python** 3.12+ & **uv** (`0.11+`)
- **PostgreSQL 16** (optional via `docker compose up -d`, or use SQLite locally for zero-setup dev)

### 1. Configure `.env`
Copy `.env.example` to `.env` at the repository root (`.env` is gitignored):

```powershell
Copy-Item .env.example .env
```

For zero-dependency local dev without PostgreSQL running, set `DATABASE_URL=sqlite+pysqlite:///./research_desk.db` in `.env` (or start PostgreSQL via `docker compose up -d` and keep the default PostgreSQL URL).

### 2. Install Dependencies
```powershell
pnpm install
cd apps/api; uv sync
```

### 3. Run Database Migrations & Seed Demo Data
```powershell
cd apps/api
uv run alembic upgrade head
uv run python -m app.db.seed
```

### 4. Start Both Servers
Terminal 1 (FastAPI + LangGraph backend on port `8000`):
```powershell
cd apps/api
uv run uvicorn app.main:app --reload --port 8000
```

Terminal 2 (Next.js frontend on port `3000`):
```powershell
cd apps/web
pnpm dev
```

Open `http://localhost:3000` in your browser.

---

## Verification Commands

```powershell
# Backend lint & tests
cd apps/api
uv run ruff check .
uv run pytest -v

# Frontend typecheck, lint, tests & production build
cd apps/web
pnpm typecheck
pnpm lint
pnpm test
pnpm build

# Regenerate OpenAPI snapshot
python scripts/generate_openapi.py
```

---

## Switching to Live Mode & Acquiring API Keys

The application runs in `RESEARCH_PROVIDER_MODE=mock` by default so every feature works offline with deterministic `DEMO DATA` fixtures.

To switch to live mode later:
1. Obtain server-side keys from your chosen providers:
   - **Gemini API (`GEMINI_API_KEY`)**: Google AI Studio (`https://aistudio.google.com/apikey`). Set `GEMINI_MODEL=gemini-2.5-flash` (or your preferred Gemini model).
   - **Market Data (`MARKET_DATA_API_KEY`)**: Choose a US equity fundamentals/quotes API (e.g., Alpha Vantage, Polygon.io, Finnhub, or Financial Modeling Prep) and implement the HTTP calls inside `LiveMarketDataProvider` (`apps/api/app/providers/live.py`).
   - **News Data (`NEWS_API_KEY`)**: Choose a financial news provider (e.g., Finnhub News, Marketaux, NewsAPI) and implement `LiveNewsProvider`.
   - **Macroeconomic Data (`MACRO_DATA_API_KEY`)**: FRED API (`https://fred.stlouisfed.org/docs/api/api_key.html`) and implement `LiveMacroProvider`.
2. Add keys **only** to your local `.env` (never commit `.env`, and never prefix keys with `NEXT_PUBLIC_`).
3. Set `RESEARCH_PROVIDER_MODE=live` in `.env` and restart the FastAPI server.
4. Check `/settings` or `GET /api/v1/config/status` to confirm readiness flags.

### Deployment Compatibility (Vercel + Render)
- **Render (`apps/api`)**: Install from `apps/api/requirements.txt` (or `uv sync`), run `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Macro separation fields (`macro_analysis`) are stored inside the existing `AgentExecution.output_json` JSON column and all new `Settings` flags (`MACRO_PROMPT_VERSION`, `MACRO_REGIME_INFERENCE_ENABLED`, `MACRO_MIN_INDICATORS_FOR_REGIME`, `MACRO_STALE_DAYS_THRESHOLD`) have safe defaults, so zero new env vars or breaking migrations are needed.
- **Vercel (`apps/web`)**: Root directory `apps/web`, build command `pnpm build`, with `NEXT_PUBLIC_API_BASE_URL` pointing to your Render backend URL.


**Backend** - https://the-research-deck.onrender.com
