# Stage 04 — LangGraph Multi-Agent Orchestration

## Tasks
1. Define typed graph state containing run metadata, company context, agent outputs/statuses, evidence, validation results, synthesis, reliability, errors, and coverage.
2. Implement graph nodes: initialize, resolve company, market, news, macro, validate/normalize, synthesis, reliability, persist, complete/fail.
3. Fan out market/news/macro branches in parallel; use LangGraph-supported parallel execution and join before validation.
4. Ensure synthesis runs only after specialist branches reach terminal states.
5. One specialist failure must not erase successful outputs. Produce partial report when at least one specialist completes; all specialist failures should fail the run.
6. Implement bounded timeouts/retries, cancellation hooks where feasible, and idempotent persistence.
7. Add progress callback/event emission at every state transition.
8. Never stream or persist hidden chain-of-thought. Store only typed user-facing outputs and safe operational metadata.
9. Keep orchestration provider-agnostic and deterministic in mock mode.
10. Write unit/integration tests for all-success, one-agent-fails, all-agents-fail, invalid evidence, and retry exhaustion.

## Acceptance gate
- Mock graph runs end-to-end with no secrets.
- Three specialist branches execute independently/parallel.
- Synthesis follows validation.
- Reliability is a deterministic non-LLM node/service.
- Partial failure semantics are tested and documented.
