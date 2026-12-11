# Stage 05 — Evidence, Reliability Engine, and Persistence

## Tasks
1. Implement evidence validation and claim/evidence linking.
2. Implement pure scoring functions for source credibility, freshness, evidence completeness, cross-source agreement, and data completeness.
3. Apply weights from `contracts/reliability-weights.json`: 30/20/20/15/15. Version formula as `1.0`.
4. Unknown/missing inputs must not be treated as perfect. Define conservative behavior and explain it in code/docs.
5. Persist run, agent execution, source, claim, claim-evidence, findings, synthesis, reliability, and event records.
6. Use transactions and appropriate unique constraints/indexes. Ensure a run cannot be marked completed before required outputs are persisted.
7. Add event sequence IDs per run for SSE replay.
8. Add migrations and repository methods; avoid N+1 query patterns.
9. Test each scoring dimension, weight sum, rounding, missing evidence, duplicated origin, partial coverage, and persistence round-trip.

## Acceptance gate
- Reliability scores are reproducible and explainable.
- Each dimension and formula inputs are persisted.
- Score is clearly labelled as evidence reliability only.
- Data can be retrieved after API restart.
