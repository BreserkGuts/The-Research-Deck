# Decision Log

| Date | Decision | Rationale | Alternatives considered | Owner |
|---|---|---|---|---|
| 2026-12-10 | Modular monolith with Next.js + FastAPI processes | Preserves Python LangGraph boundary while avoiding agent microservices | Single Node backend; distributed microservices | Product spec |
| 2026-12-10 | Mock-first provider adapters | Build and verify foundation before API keys exist | Block implementation on credentials | Product spec |
