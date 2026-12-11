# 02 — Requirements

Priority labels: **P0** must-have foundation/MVP, **P1** valuable MVP enhancement, **P2** future scope.

## Hard functional requirements
| ID | Priority | Requirement | Acceptance criteria |
|---|---|---|---|
| FR-01 | P0 | Create research run | Accept ticker, mode, research question; validate input; return run ID and `queued` status |
| FR-02 | P0 | Resolve company context | Provider interface returns symbol, company name, exchange, currency; mock provider works offline |
| FR-03 | P0 | Execute specialist agents in parallel | Market, News, Macro are independent LangGraph nodes; one failure does not erase other outputs |
| FR-04 | P0 | Typed agent outputs | Pydantic schemas enforce summary, findings, metrics, evidence refs, limitations, status |
| FR-05 | P0 | Validate/normalize evidence | Check URL, publisher, publication/retrieval time, source type, duplicate origin, claim association |
| FR-06 | P0 | Synthesize | Fourth agent runs after validation; outputs executive summary, outlook classification, bull/base/bear considerations, disagreements, caveats |
| FR-07 | P0 | Deterministic reliability | Compute five weighted dimensions; persist breakdown, formula version, explanation |
| FR-08 | P0 | Persist lifecycle | Persist run, agent status, evidence, claims, synthesis, reliability, event history |
| FR-09 | P0 | Stream progress | SSE sends queued/running/agent/validation/synthesis/completed/failed events; supports reconnect |
| FR-10 | P0 | Report UI | Show summary, agent sections, evidence, timestamps, limitations, disagreements, coverage and reliability |
| FR-11 | P0 | History | List and retrieve previous runs |
| FR-12 | P0 | Mock mode | All core journeys work with deterministic fixture providers and no API keys |
| FR-13 | P0 | Safe configuration | Secrets only on backend; `.env.example`; fail clearly if live mode selected without keys |
| FR-14 | P0 | Documentation | Setup, architecture, API, schema, runbook, decisions, limitations, build log |
| FR-15 | P1 | Markdown export | Download report with evidence links and generated-at metadata |
| FR-16 | P1 | PDF export | Print-friendly report; clearly mark demo/stale data |
| FR-17 | P1 | Watchlist | Save tickers for quick access |
| FR-18 | P2 | NSE/BSE support | Add India-market provider adapters without changing orchestration contracts |
| FR-19 | P2 | Multi-company/portfolio | Extend request model and orchestration carefully |
| FR-20 | P2 | Shared workspaces | Roles, collaboration, review comments |

## Soft / non-functional requirements
- **NFR-01 Traceability:** Every factual finding should link to one or more evidence records, or explicitly be marked as an interpretation/unsupported hypothesis.
- **NFR-02 Freshness:** Every data item carries source timestamp and retrieval timestamp; stale data is visibly labelled.
- **NFR-03 Security:** No API key in browser bundle, logs, source control, screenshots, fixtures, or error responses.
- **NFR-04 Reliability:** Bounded timeouts/retries; provider fallback; partial reports on isolated agent failure.
- **NFR-05 Performance:** Quick mode target < 60 seconds in configured live environment; Deep mode target < 180 seconds. These are goals, not guarantees; mock mode should complete quickly.
- **NFR-06 Accessibility:** WCAG 2.2 AA target; keyboard navigation, focus indicators, semantic labels, reduced-motion support.
- **NFR-07 Responsiveness:** Mobile, tablet, desktop; report tables collapse gracefully.
- **NFR-08 Maintainability:** Domain modules, typed contracts, provider interfaces, no business logic in route handlers.
- **NFR-09 Observability:** Structured logs with run ID, agent name, duration, status; redact secrets and user-sensitive values.
- **NFR-10 Testability:** Deterministic fake providers, isolated scoring tests, API integration tests, UI tests.
- **NFR-11 Explainability:** Never expose hidden chain-of-thought; show concise rationale and evidence.
- **NFR-12 Data integrity:** Transactional persistence; idempotent state transitions; unique event IDs.
- **NFR-13 Graceful degradation:** Missing sources lower coverage/reliability and narrow conclusions; never silently hide missing evidence.
- **NFR-14 Educational safety:** No personalized financial advice, buy/sell instruction, return guarantee, or fabricated live price.

## Validation rules
- Ticker: uppercase alphanumeric with optional dot/hyphen, 1–12 chars; provider confirms symbol.
- Mode: `quick` or `deep`.
- Research question: 10–1000 chars.
- Maximum one ticker per run in MVP.
- Reject unknown mode, malformed ticker, oversized input, unsupported market.
- Rate-limit run creation in production; add user ownership before public launch.
