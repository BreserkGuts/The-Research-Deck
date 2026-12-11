# Stage 09 — Quality, Security, Testing, and Documentation

## Tasks
1. Run formatting, lint, type checks, backend tests, frontend tests, and end-to-end tests.
2. Add tests for input validation, provider failure, agent parallelism, partial reports, evidence provenance, scoring, SSE reconnect, and report rendering.
3. Review dependency versions and lockfiles; remove unused packages.
4. Audit all files for secrets, unsafe logging, client-exposed keys, permissive CORS, and unsafe HTML rendering.
5. Add rate-limit extension point and clear single-user/local-only warning until authentication is implemented.
6. Add accessibility review and responsive screenshots if the environment supports them.
7. Update setup instructions, API docs, architecture, diagrams, data model, decision log, limitations, and build log.
8. Ensure all sample/demo data carries visible demo markers.
9. Document how to switch from mock to live mode after credentials are supplied, without including any actual key.
10. Provide troubleshooting for PostgreSQL, migrations, ports, CORS, SSE, and missing env values.

## Acceptance gate
- All available checks run; results are recorded accurately.
- No secrets in repository.
- Documentation matches actual implementation.
- Known limitations are explicit.
