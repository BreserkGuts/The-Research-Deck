# 00 — Product Decisions

## 1. Product identity
- **Name:** The Research Desk
- **Descriptor:** A Multi-Agent Investment Research Assistant
- **Tagline:** Independent research · Verifiable evidence · Transparent analysis
- **Primary promise:** Turn one ticker and a defined research scope into a sourced research brief, with uncertainty and evidence quality visible.
- **Audience:** Students, aspiring investors, financial learners, finance clubs, and research teams preparing first-draft research.
- **Positioning:** Educational research workflow and evidence organizer; not a trading tool or personalized financial adviser.

## 2. MVP boundary
1. US-listed equities only.
2. One ticker per research run.
3. Quick Research and Deep Research modes.
4. Three specialist agents run independently and in parallel:
   - Market Intelligence
   - News & Sentiment
   - Macroeconomic Context
5. Validate and normalize evidence.
6. Run Research Synthesis only after specialist outputs are complete or explicitly marked unavailable.
7. Calculate reliability with a deterministic, inspectable scoring engine.
8. Persist the run, evidence, agent findings, synthesis, and reliability breakdown.
9. Stream progress via Server-Sent Events.
10. Present a research memo with sources, timestamps, caveats, coverage, and bull/base/bear considerations.

## 3. Important architectural decision
The presentation specifies a **monolithic full-stack application** and a dedicated Python service for stateful agent execution. Implement this as a **modular monolith with two deployable processes in one repository**:
- `apps/web`: Next.js UI and same-origin BFF/proxy routes where useful.
- `apps/api`: FastAPI application containing domain modules, orchestration, provider adapters, persistence, and SSE.
- One PostgreSQL database.
- One shared API contract/OpenAPI document.
This avoids premature microservices while respecting the presentation's Python/LangGraph execution boundary. Do not create separate independently deployed microservices for each agent.

## 4. Technology decisions
| Layer | Choice | Notes |
|---|---|---|
| Frontend | Next.js App Router, React, TypeScript | Responsive web app |
| Styling | Tailwind CSS + shadcn/ui | Accessible components |
| Charts | Recharts | Simple price/metric visualizations; do not fake live values |
| Backend | Python 3.12+, FastAPI, Pydantic v2 | Typed REST API |
| Agent orchestration | LangGraph | Parallel specialists, validation, synthesis, checkpoints |
| LLM provider | Gemini adapter (initial target) | Disabled/stubbed without key |
| Database | PostgreSQL | SQLAlchemy 2 + Alembic |
| Persistence | PostgreSQL | Runs, events, evidence, claims, outputs |
| Live updates | SSE | Progress events; reconnect with event IDs |
| Testing | Pytest, HTTPX; Vitest/RTL; Playwright | Mock-first |
| Package managers | pnpm (web), uv (Python) | Pin versions and commit lockfiles |
| Deployment targets (later) | Vercel + Render/Railway + Neon | As described in source slides; not required now |

Use a root-level `Makefile` or task runner for consistent commands. Do not introduce Redis/Celery for MVP; the initial run lifecycle is managed within FastAPI/LangGraph with persisted state and bounded execution. Document the scaling path.

## 5. User experience decisions
- Landing/dashboard explains what the tool does and its educational boundary.
- New research form: ticker, optional company name (resolved/verified by adapter), mode, research question/scope.
- Show the execution pipeline with status and timestamps.
- Do not display private model chain-of-thought. Display concise findings, source-backed rationale, calculations, limitations, and status only.
- Report has tabs/sections: Overview, Market, News, Macro, Evidence, Reliability, Methodology.
- Outlook label is a synthesis classification, not a buy/sell recommendation.
- Show `Not available` / `Insufficient evidence` rather than fabricate missing provider data.
- A partial report is allowed if one specialist fails; mark the failed dimension and reduce coverage/reliability.
- All sample figures and sample reports must be labelled **DEMO DATA**.

## 6. Reliability model
Use the slide-proposed weights as the initial configurable model:
- Source credibility: 30%
- Data freshness: 20%
- Evidence completeness: 20%
- Cross-source agreement: 15%
- Data completeness: 15%

Score each dimension 0–100 with deterministic rules and store raw inputs, formula version, and explanation. Overall score = weighted sum. This score measures evidence reliability only; it is not investment confidence, probability of return, prediction accuracy, or a buy/sell signal. Weights are proposed design choices and should be revisited after evaluation.

## 7. Naming and visual system
- Product name: The Research Desk
- Wordmark: “THE RESEARCH DESK”
- Symbol: a minimal open research folio / stacked document with a small evidence-check mark, avoiding stock-market clichés (bull, bear, candlestick, rocket).
- Palette: Ink `#11151D`, panel `#1B2230`, warm paper `#F4F1E8`, muted gold `#CDBB91`, blue `#7FA7D8`, lavender `#A99BCB`, green `#83B49A`, text `#E8E6E0`.
- Typography: Inter (UI) with a restrained editorial serif such as Source Serif 4 for report headings; provide system fallbacks.
- Visual style: institutional editorial research desk; high contrast, restrained accents, spacious cards, thin borders, no neon/glow.
- Assets are in `assets/`. Use SVG as the source of truth; PNG exports may be generated locally if needed.
