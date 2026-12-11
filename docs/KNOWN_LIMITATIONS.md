# Known Limitations

- Live market, news, and macro provider integrations are intentionally disabled placeholders (`ProviderNotConfiguredError`) until specific data vendors are selected and server-side API credentials are supplied.
- `LiveGeminiLLMProvider` is wired via `google-genai` when `GEMINI_API_KEY` is configured, while specialist data providers still require vendor-specific HTTP implementation.
- Authentication and multi-user authorization are not yet implemented; the app runs in local single-user development mode with a visible warning.
- MVP scope is one US-listed equity ticker per research run; non-US suffixes (e.g., `.NS`, `.BO`, `.L`) are rejected with `422 UNSUPPORTED_TICKER`.
- Reliability weights (`30/20/20/15/15`) are proposed design choices and require empirical evaluation; the score measures evidence quality only, not investment confidence.
- Demo fixtures are synthetic educational data (`is_demo=true`) and are visibly labelled **DEMO DATA**.
- Automated Playwright browser E2E tests were not executed in this environment; backend integration/API/SSE tests (16/16), frontend component tests (4/4), TypeScript checks, ESLint, and Next.js production build all passed.
