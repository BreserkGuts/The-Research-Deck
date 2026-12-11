# Stage 01 — Repository, Git, Toolchain, and Environment

Read `prompts/00-master-instructions.md` first.

## Tasks
1. Inspect the workspace. If it is empty, create the repository structure in `docs/03-architecture.md`. If existing project files exist, inventory them and preserve useful work; do not overwrite blindly.
2. Initialize Git at the repository root if not already initialized.
3. Create `.gitignore` before any local `.env`; use the supplied ignore policy and ensure `.env.example` is tracked.
4. Create `.env.example` from the blueprint. Do not create or populate `.env` with fake keys.
5. Add root README, Makefile, docs, diagrams, assets, contracts, and prompt files from this package.
6. Check installed versions of Node, pnpm, Python, uv, and PostgreSQL/Docker. Choose compatible pinned versions and document them.
7. Create workspace configuration for pnpm and Python project configuration with `pyproject.toml`.
8. Add pre-commit or equivalent formatting/lint hooks if lightweight and compatible.
9. Configure Git user only if already provided by environment; otherwise do not invent identity.
10. Ask for no user input unless truly required. In particular, do not invent a remote URL. If none exists, leave remote unset and note that the user must supply it before push.
11. Create initial commit only if identity is configured. Never push without an explicitly supplied remote and authorization.

## Acceptance gate
- `git status` clean after commit, or explain why no commit was possible.
- `.gitignore` verified to ignore `.env` but not `.env.example`.
- Toolchain versions and exact setup commands documented.
- No secrets present in tracked files.
- Build log updated.
