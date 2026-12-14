# 04 — Data Model and API Design

## Core entities
### ResearchRun
- `id`: UUID
- `ticker`: string
- `company_name`: nullable string
- `exchange`: nullable string
- `research_question`: string
- `mode`: `quick | deep`
- `status`: `queued | running | completed | failed`
- `coverage_percent`: 0–100
- `created_at`, `started_at`, `completed_at`
- `error_code`, `error_message` (safe, user-facing)
- `config_snapshot`: JSON (non-secret run settings)

### AgentExecution
- `id`, `run_id`
- `agent_type`: `market | news | macro | synthesis`
- `status`: `pending | running | completed | failed | skipped`
- `started_at`, `completed_at`, `duration_ms`
- `summary`, `limitations[]`, `error_code`
- `output_json` (validated structured output)

### EvidenceSource
- `id`, `run_id`
- `url`, `title`, `publisher`, `source_type`
- `published_at`, `retrieved_at`
- `credibility_tier`, `content_hash`, `origin_key`
- `snippet` (short factual excerpt/summary; respect provider terms)
- `is_demo`, `is_stale`, `metadata_json`

### Claim
- `id`, `run_id`, `agent_type`
- `text`, `claim_type` (`fact | interpretation | hypothesis`)
- `confidence_label` (`low | medium | high`) only when grounded by rubric
- `created_at`

### ClaimEvidence
- `claim_id`, `evidence_source_id`
- `relationship` (`supports | contradicts | context`)
- composite primary key

### ResearchFinding
- `id`, `run_id`, `agent_type`
- `heading`, `body`, `importance`
- `claim_ids[]` or relation table
- `created_at`

### SynthesisReport
- `run_id` unique
- `outlook`: `positive | mixed | cautious | insufficient_evidence`
- `executive_summary`
- `bull_case[]`, `base_case[]`, `bear_case[]`
- `key_risks[]`, `disagreements[]`, `limitations[]`
- `methodology_version`, `generated_at`

### ReliabilityScore
- `run_id` unique
- `overall_score` 0–100
- `source_credibility_score`
- `freshness_score`
- `evidence_completeness_score`
- `cross_source_agreement_score`
- `data_completeness_score`
- `weights_json`, `inputs_json`, `explanation_json`
- `formula_version`, `calculated_at`

### RunEvent
- `id` monotonically increasing per run (or UUID plus sequence)
- `run_id`, `event_type`, `status`, `message`, `agent_type`
- `payload_json` (safe public metadata only)
- `created_at`

## REST endpoints
Base: `/api/v1`

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness including DB |
| POST | `/research-runs` | Create run and enqueue/launch execution |
| GET | `/research-runs` | List history with `ticker`, `status`, `limit`, `cursor` |
| GET | `/research-runs/{run_id}` | Run metadata and status |
| GET | `/research-runs/{run_id}/report` | Complete or partial report |
| GET | `/research-runs/{run_id}/events` | Replay persisted events |
| GET | `/research-runs/{run_id}/stream` | SSE stream |
| POST | `/research-runs/{run_id}/cancel` | Best-effort cancellation |
| GET | `/methodology/reliability` | Weights, formula version, interpretation |
| GET | `/config/status` | Enabled/disabled provider flags, never secrets |
| GET | `/research-runs/{run_id}/export.md` | Markdown export |

### Create request
```json
{
  "ticker": "AAPL",
  "research_question": "What are the main opportunities and risks over the next 12 months?",
  "mode": "quick"
}
```

### Create response
```json
{
  "id": "uuid",
  "ticker": "AAPL",
  "status": "queued",
  "created_at": "2026-12-10T10:00:00Z",
  "stream_url": "/api/v1/research-runs/uuid/stream"
}
```

### Report response (shape)
```json
{
  "run": {"id":"uuid","ticker":"AAPL","status":"completed","mode":"quick"},
  "company": {"name":"Example Corp","exchange":"NASDAQ","currency":"USD"},
  "outlook": "mixed",
  "executive_summary": "DEMO DATA — ...",
  "coverage_percent": 92,
  "findings": [],
  "claims": [{"id":"uuid","text":"...","claim_type":"fact","evidence_ids":[]}],
  "evidence": [{"id":"uuid","title":"...","url":"https://example.test","published_at":null,"retrieved_at":"...","is_demo":true}],
  "bull_case": [],
  "base_case": [],
  "bear_case": [],
  "disagreements": [],
  "limitations": [],
  "reliability": {
    "overall_score": 86,
    "formula_version": "1.0",
    "dimensions": {
      "source_credibility":{"score":80,"weight":0.30},
      "freshness":{"score":90,"weight":0.20},
      "evidence_completeness":{"score":85,"weight":0.20},
      "cross_source_agreement":{"score":80,"weight":0.15},
      "data_completeness":{"score":95,"weight":0.15}
    },
    "disclaimer":"Evidence reliability is not investment confidence or a prediction."
  },
  "macro_analysis": {
    "prompt_version": "2.0",
    "data_status": "complete",
    "observed_indicators": [],
    "inferred_regime": null,
    "separation_enforced": true,
    "warnings": []
  },
  "generated_at": "..."
}
```

## SSE contract
Content type: `text/event-stream`; heartbeat comments every 15–30 seconds. Include `id:` for replay.
Event names:
- `run.queued`
- `run.started`
- `agent.started`
- `agent.progress`
- `agent.completed`
- `agent.failed`
- `evidence.validated`
- `synthesis.started`
- `reliability.calculated`
- `run.completed`
- `run.failed`

Example:
```text
id: 17
event: agent.completed
data: {"run_id":"...","agent":"market","status":"completed","message":"Market research ready","completed_at":"..."}

```
Do not stream model prompts, private reasoning, tokens, API keys, raw provider credentials, or unredacted exceptions.

## Error model
```json
{
  "error": {
    "code": "PROVIDER_NOT_CONFIGURED",
    "message": "Live market data is not configured. Switch to Demo mode or add the server-side provider key.",
    "request_id": "..."
  }
}
```
Use consistent HTTP codes: 400 validation, 404 unknown run, 409 invalid transition, 422 unsupported ticker/market, 429 rate limit, 500 unexpected error, 503 dependency unavailable.
