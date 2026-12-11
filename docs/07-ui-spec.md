# 07 — UI and Interaction Specification

## Global shell
- Dark ink background with warm-paper report surfaces as an accent.
- Left navigation on desktop: Overview, New Research, History, Methodology.
- Compact mobile navigation.
- Header: wordmark, environment badge (`DEMO` / `LIVE`), configuration indicator.
- No decorative stock-market clichés, neon gradients, or fake market tickers.

## Dashboard
- Hero: “Research beyond the headline.”
- Primary CTA: Start research.
- Recent research table/cards: ticker, company, mode, status, created date, reliability if completed.
- Explain the 3 specialist dimensions and independent synthesis.
- Clearly disclose educational use and no personalized financial advice.

## New Research form
- Ticker input with uppercase normalization.
- Research question textarea.
- Quick / Deep mode selector with concise explanation.
- Provider mode is configuration-level, not user-controlled in production; local Demo mode is visible.
- Checkbox/acknowledgment: “I understand this is educational research, not financial advice.”
- Loading, validation, empty, and error states.

## Progress page
- Pipeline stages: Request → Retrieve → Analyze → Validate → Synthesize → Publish.
- Three parallel specialist cards with statuses.
- Live event timeline with timestamps.
- Explain partial failures; never imply completion if a stage failed.
- Reconnect SSE using last event ID; fallback to polling if SSE disconnects.

## Report
- Header: ticker/company, generated timestamp, mode, run status, DEMO badge when applicable.
- Summary and outlook label (`Positive`, `Mixed`, `Cautious`, `Insufficient evidence`).
- Coverage and reliability shown separately.
- Five reliability dimensions and weights.
- Bull/base/bear considerations presented as scenarios, not predictions.
- Market, news, macro sections.
- Evidence table/drawer: title, publisher, type, publication date, retrieval date, URL, claim relationships.
- Disagreements and limitations in a prominent section.
- Methodology and disclaimer always available.

## Accessibility
- Keyboard-operable tabs/dialogs, visible focus, semantic headings, sufficient contrast.
- Charts include text summaries and labels.
- Status is not conveyed by color alone.
- Respect `prefers-reduced-motion`.
