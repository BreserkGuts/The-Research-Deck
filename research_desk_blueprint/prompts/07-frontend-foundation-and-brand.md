# Stage 07 — Next.js Frontend, Design System, and Brand Assets

## Tasks
1. Build `apps/web` with Next.js App Router, React, TypeScript, Tailwind, and shadcn/ui.
2. Implement global shell, navigation, responsive layout, theme tokens, typography, and reusable UI primitives.
3. Use supplied SVG assets from `assets/brand` and background texture from `assets/backgrounds`. Preserve exact palette and logo proportions.
4. Build dashboard, new research form, progress page, report page, history, and methodology pages as specified in `docs/07-ui-spec.md`.
5. Create typed API client from OpenAPI or shared contracts; keep API base URL configurable.
6. Implement loading, empty, error, partial, stale, and demo states.
7. Add accessible components: semantic landmarks, keyboard interaction, visible focus, contrast, reduced motion.
8. Never put API keys in client env. Display only non-secret config flags.
9. Use polished editorial design, not generic dashboard boilerplate. No fake real-time stock prices or fabricated metrics.
10. Add component tests and responsive checks.

## Acceptance gate
- All routes render on desktop and mobile.
- Demo mode clearly visible.
- UI communicates educational/non-advice boundary.
- Logo and colors consistent.
- Lint, typecheck, and tests pass.
