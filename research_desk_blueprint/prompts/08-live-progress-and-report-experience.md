# Stage 08 — Connect Frontend to API and Complete Report Experience

## Tasks
1. Wire form submission to create-run endpoint.
2. On success, navigate to progress page and subscribe to SSE.
3. Implement reconnect with last event ID; use polling fallback with backoff if SSE is unavailable.
4. Display the six-step workflow and three parallel agent cards.
5. On completion, navigate/show report. On partial result, explain failed/missing dimensions.
6. Build report sections: Overview, Market, News, Macro, Evidence, Reliability, Methodology.
7. Make each claim's evidence inspectable; include publisher, URL, timestamps, source type, and supports/contradicts relationship.
8. Show reliability score and all five weighted dimensions; separate it visually from outlook and coverage.
9. Implement Markdown export; PDF only if it can be completed without compromising core work.
10. Ensure no hidden chain-of-thought is exposed.
11. Add Playwright flow: create demo run, observe progress, inspect report, open history, export markdown.

## Acceptance gate
- Full end-to-end user journey works locally with mock data and no API keys.
- SSE and reconnect behavior tested.
- Partial report and failed run states are clear.
