# The Research Desk — Autonomous Build Blueprint

**Product:** The Research Desk  
**Tagline:** Independent research · Verifiable evidence · Transparent analysis  
**Purpose:** A multi-agent investment research assistant that turns one equity research question into a sourced, explainable research memo.

This package is an implementation-ready product and engineering specification for an autonomous coding agent (Antigravity). It deliberately establishes the application foundation without requiring live API keys. All external providers and LLM calls must be adapter-based and safely stubbed in development until credentials are supplied.

## Start here
1. Read `docs/00-product-decisions.md`.
2. Read `docs/01-personas-and-user-journeys.md`.
3. Review `docs/02-requirements.md`, `docs/03-architecture.md`, and `docs/04-data-model-and-api.md`.
4. Inspect the Mermaid diagrams in `diagrams/`.
5. Execute the stage prompts in `prompts/` in numerical order. Do not skip the verification gates.
6. Keep `docs/BUILD_LOG.md`, `docs/DECISIONS.md`, and `docs/KNOWN_LIMITATIONS.md` updated throughout.

## Source alignment
The uploaded CA-2 presentation describes:
- Three independent specialist investigations: market intelligence, news & sentiment, and macroeconomic context.
- Evidence validation/normalization before a fourth research-synthesis agent.
- A separate deterministic reliability engine, not another LLM agent.
- Quick and Deep Research modes; visible states `queued → running → completed / failed`.
- Claim-level sources, timestamps, limitations, disagreements, coverage, and a reliability breakdown.
- Initial stack: Next.js / React / TypeScript, Tailwind / shadcn/ui, Python / FastAPI, LangGraph, Gemini API, PostgreSQL, SSE.
- Proposed reliability weights: source credibility 30%, freshness 20%, evidence completeness 20%, cross-source agreement 15%, data completeness 15%.
- Initial feasibility boundary: one US-listed equity per run; future expansion includes NSE/BSE, competitors, portfolios, watchlists, and more agents.

The detailed source is `source/CA2_PPT.pdf`. The specification expands implementation details where the presentation is intentionally high-level. Such decisions are recorded as product/engineering decisions, not as claims that the slides specified them.

## Non-goals for this foundation milestone
- No production API keys or paid-provider dependency.
- No live market-data guarantees.
- No investment recommendations, personalized advice, brokerage integration, order placement, or guaranteed forecasts.
- No production deployment or real user authentication provider required to validate the local foundation.

## Definition of foundation complete
- Both applications boot locally using documented commands.
- Database migrations and seed data work.
- Frontend can create a research run against deterministic mock providers.
- FastAPI orchestrates a complete mock run and persists results.
- SSE streams progress events.
- Report view displays findings, evidence, limitations, disagreements, reliability dimensions, and coverage.
- Unit/integration tests pass with no secrets.
- `.env.example`, `.gitignore`, setup instructions, API docs, diagrams, and decision logs are maintained.
- Git repository is initialized and connected only when the user supplies a remote URL; never invent credentials or push to an unknown remote.
