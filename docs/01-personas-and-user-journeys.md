# 01 — User Personas and Journeys

## Persona A — The Financial Learner
**Profile:** University student or self-directed learner beginning to understand public markets.  
**Goal:** Understand why a company is being discussed and learn what metrics and macro forces mean.  
**Pain points:** Scattered sources, jargon, uncertain credibility, difficulty distinguishing fact from opinion.  
**Needs:** Plain-language definitions, transparent source links, timestamps, guided explanations, visible uncertainty.  
**Success:** Can explain the key evidence and caveats after reading a memo.  
**MVP permissions:** Create and view own research runs; export memo.

## Persona B — The Aspiring Investor
**Profile:** Individual researching a US-listed company before making their own decision.  
**Goal:** Assemble market, news, and macro context efficiently.  
**Pain points:** Time-consuming manual comparison; stale or contradictory information; overconfident AI summaries.  
**Needs:** Quick/Deep modes, bull/base/bear considerations, source inspection, disagreement flags, historical saved reports.  
**Success:** Gets a structured research starting point and knows what still needs verification.  
**MVP permissions:** Create, revisit, compare, and export own reports. Product must not imply personalized advice.

## Persona C — The Student Research Lead
**Profile:** Finance-club lead, project teammate, or early-career analyst preparing a first-draft research memo.  
**Goal:** Produce a traceable memo that can be discussed and reviewed by others.  
**Pain points:** Inconsistent research formats, hard-to-audit claims, duplicated evidence, missing provenance.  
**Needs:** Claim-level citations, consistent sections, coverage summary, methodology, exportable Markdown/PDF, reproducible run metadata.  
**Success:** A reviewer can trace key claims to evidence and identify gaps quickly.  
**MVP permissions:** Same individual workspace in MVP; shared workspaces and collaboration are future scope.

## Primary journeys

### Journey 1 — Start research
1. User opens dashboard.
2. Enters ticker (e.g. `AAPL`) and research question.
3. Chooses Quick or Deep.
4. UI validates ticker format and confirms educational-use disclaimer.
5. User submits; API creates a run with `queued` status.
6. UI opens run progress view and subscribes to SSE.

### Journey 2 — Observe research
1. Status changes to `running`.
2. Orchestrator resolves company context.
3. Market, News, and Macro agents execute independently in parallel.
4. Each agent posts progress and typed output.
5. Validation checks schema, timestamps, source metadata, duplicates, and missing fields.
6. Synthesis agent reconciles findings and preserves disagreements.
7. Reliability engine computes dimensions deterministically.
8. Run becomes `completed` or `failed`; partial completion is represented explicitly.

### Journey 3 — Inspect memo
1. User opens Overview.
2. Reads research outlook, executive summary, coverage, and reliability.
3. Opens each research dimension.
4. Opens a claim to inspect supporting evidence, source timestamp, and limitations.
5. Reviews conflicting claims and methodology.
6. Saves/exports Markdown; PDF export may be implemented as an MVP enhancement after Markdown.

### Journey 4 — Revisit history
1. User opens Research History.
2. Filters by ticker/status/date.
3. Opens a saved report.
4. Compares run timestamps and methodology versions; do not imply historical prices are current.
