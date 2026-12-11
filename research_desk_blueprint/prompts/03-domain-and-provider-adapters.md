# Stage 03 — Domain Contracts and Provider Adapters

## Tasks
1. Implement typed Pydantic schemas for research request, company context, agent result, finding, metric, evidence, claim, synthesis, reliability, run event, and report.
2. Define Python Protocol/ABC interfaces for:
   - Company resolver / market data
   - News retrieval
   - Macro data
   - LLM structured generation
3. Implement deterministic mock adapters for each provider. All fixture records must be marked demo and include deterministic timestamps.
4. Implement live adapter placeholders with clear `ProviderNotConfiguredError`; do not make real network calls or require keys in this stage.
5. Normalize provider outputs into common evidence schema. Deduplicate syndicated/origin-equivalent evidence.
6. Validate URLs and timestamps; reject malformed records; preserve unavailable fields as null.
7. Add provider factory selected by server-side settings.
8. Add unit tests for each adapter, schema validation, deduplication, missing data, and live-mode missing-key behavior.
9. Document how a future real provider is added without changing graph nodes.

## Acceptance gate
- Mock adapters return stable, typed outputs offline.
- No fabricated live data.
- Provider interfaces are independent of agent/orchestration logic.
- Tests pass and docs updated.
