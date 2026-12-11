# Stage 06 — REST API, Run Lifecycle, and SSE

## Tasks
1. Implement endpoints in `docs/04-data-model-and-api.md` under `/api/v1`.
2. `POST /research-runs` validates request, persists queued run, starts execution, and returns run ID + stream URL.
3. Implement history pagination and report retrieval.
4. Implement SSE with correct `text/event-stream`, event IDs, heartbeat, reconnect/replay using `Last-Event-ID`, and safe event payloads.
5. Add event replay endpoint and best-effort cancellation endpoint.
6. Ensure no secrets, raw prompts, chain-of-thought, or raw exception trace is exposed.
7. Add consistent HTTP error handling and request correlation IDs.
8. Regenerate OpenAPI snapshot.
9. Add API tests for all endpoints, invalid input, unknown run, partial report, reconnect/replay, and mock end-to-end flow.

## Acceptance gate
- Create → queued → running → completed is observable.
- SSE receives meaningful status and agent events.
- Report/history endpoints return persisted data.
- Tests pass without external credentials.
