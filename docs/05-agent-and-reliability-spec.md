# 05 — Agent Contracts and Reliability Scoring

## Shared agent output contract
Every specialist returns validated structured data:
```json
{
  "agent": "market",
  "status": "completed",
  "summary": "Concise, user-facing summary.",
  "findings": [
    {
      "heading": "Revenue trend",
      "body": "Evidence-led explanation.",
      "claim_type": "fact",
      "evidence_refs": ["evidence-local-id"],
      "importance": "high"
    }
  ],
  "metrics": [{"name":"revenue_growth","value":null,"unit":"percent","period":"FY","as_of":null}],
  "limitations": [],
  "source_ids": []
}
```
Never force a numerical metric when the provider does not return one. Null means unavailable, not zero.

## Specialist responsibilities
### 1. Market Intelligence
- Price and historical performance context, if configured.
- Financial statements, ratios, valuation metrics, and relevant trends.
- Explain metric definitions in plain language.
- Flag missing periods, currency, restatements, and stale values.
- No target price or buy/sell recommendation in MVP.

### 2. News & Sentiment
- Company and industry news; catalyst themes and source context.
- Classify sentiment only with a documented rubric.
- Separate article fact from publisher opinion and model interpretation.
- Deduplicate syndicated stories by origin/content hash.
- Include publication and retrieval timestamps.

### 3. Macroeconomic Context
- Rates, inflation, growth, currency, and economic factors relevant to the company/sector.
- Explain why each factor may matter; do not claim causality without evidence.
- Identify geography and time period for every macro indicator.
- **Observed vs. Inferred Separation (Prompt v2.0):** Strictly separate `observed_indicators` (factual provider series with `status`: `observed | missing | stale`) from `inferred_regime` (`claim_type`: `interpretation | hypothesis`, never `fact`). Never fabricate or backfill missing (`null`) indicators; fall back to conservative deterministic rules if model output is malformed or cites unobserved indicators.

### 4. Research Synthesis
- Runs after specialist work and evidence validation.
- Reconciles findings; highlights agreement and disagreement.
- Produces executive summary, outlook classification, bull/base/bear considerations, risks, and limitations.
- Every factual statement must cite evidence IDs.
- Do not expose private chain-of-thought. Return concise rationale, not hidden reasoning.

## Deterministic reliability engine
Initial weights (configurable, versioned):
| Dimension | Weight | Example inputs |
|---|---:|---|
| Source credibility | 0.30 | Publisher/source tier, primary vs secondary, source metadata completeness |
| Data freshness | 0.20 | Age relative to data type's freshness window; publication and retrieval times |
| Evidence completeness | 0.20 | Proportion of material claims with valid supporting evidence |
| Cross-source agreement | 0.15 | Agreement/contradiction rate across independent origins; avoid counting syndication as independent |
| Data completeness | 0.15 | Completion of required fields and coverage across the three specialist dimensions |

Formula: `overall = round(sum(dimension_score * weight))`, bounded 0–100.

Implementation requirements:
- Each dimension has a pure function with unit tests.
- Store dimension scores, inputs, weights, explanation, and formula version.
- Unknown values must not be silently treated as perfect; use conservative neutral/penalty policy documented in code.
- If no evidence is available, return `null` or a clearly labelled insufficient-evidence state rather than an arbitrary high score.
- Display weights and dimension descriptions in the UI.
- Score is evidence quality, not probability of success, investment confidence, or forecast quality.

## Mock provider rules
- Include deterministic fixtures for at least two fictional/demo tickers or clearly marked real ticker fixtures with invented values. Prefer fictional symbol `DEMO` to avoid misleading users.
- Every fixture item must set `is_demo=true` and show a visible DEMO DATA badge.
- Do not make network requests in mock mode.
- Add tests proving the mock workflow completes without environment secrets.
