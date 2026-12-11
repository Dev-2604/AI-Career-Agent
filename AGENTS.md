# AI Career Agent — Instructions for AI Coding Agents

You are working in the **AI Career Agent** repository, a multi-user career platform under active development. Follow these instructions before inspecting or modifying code.

## Mandatory reading order

1. Read [`docs/README.md`](docs/README.md) for project purpose and current status.
2. Read the relevant sections of [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) to understand intended behaviour and what is implemented versus planned.
3. Read [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) before changing system boundaries, database models, APIs, or integrations.
4. Follow [`docs/DEVELOPMENT.md`](docs/DEVELOPMENT.md) for coding, security, testing, and implementation rules.
5. Check [`docs/CHANGELOG.md`](docs/CHANGELOG.md) and the actual repository history before recording completed work.

## Repository facts

- Backend entry point: `backend/app/main.py`.
- Start locally from the repository root with `uvicorn app.main:app --reload --app-dir backend`.
- Test suite: `pytest -q` from the repository root.
- API prefix: `/api/v1` by default.
- Database: PostgreSQL through SQLAlchemy and Psycopg; tests currently use in-memory SQLite fixtures.
- Existing modules include authentication, candidate profiles, job preferences, resume upload/parsing, GitHub OAuth/token lifecycle, and GitHub repository analysis.
- `backend/app/agents/` is currently empty. Do not assume an agent or LLM workflow already exists.
- Job tables, generated-document tables, notification tables, application tables, and scan-run tables are persistence foundations; they do not mean the complete workflows have been implemented.

## Required behaviour when working

- Verify existing functionality before changing it. Inspect the route, schema, service, model, migration, and tests relevant to the task.
- Extend existing services where appropriate. Do not create duplicate authentication, resume parsing, GitHub OAuth, token storage, or repository analysis pipelines.
- Keep the product generic and multi-user. Never hard-code a specific candidate, email, resume, GitHub account, job role, or location.
- Preserve strict user-level data isolation. Every candidate-owned resource must be checked against the authenticated user or a verified ownership chain.
- Keep route handlers thin and place domain logic in services.
- Add or update schemas, migrations, and tests as required.
- Do not invent candidate facts or treat GitHub repository metadata as proof of personal proficiency or authorship.
- Do not implement unauthorized job-board scraping. Use permitted APIs, feeds, or employer ATS sources and respect provider terms and rate limits.
- Do not auto-submit applications. Candidate review and explicit action are required.
- Never expose secrets, tokens, passwords, uploaded resume content, or private user data in logs, responses, examples, or commits.

## Before finishing a task

1. Run the relevant tests and, for significant changes, run `pytest -q`.
2. Report the exact test result. Do not claim tests pass unless they were run successfully.
3. Update `docs/CHANGELOG.md` after significant implementation changes, including date, objective, implemented work, affected files, bug fixes, known issues, and pending tasks.
4. Update `docs/ARCHITECTURE.md` and `docs/REQUIREMENTS.md` whenever system structure or product behaviour changes.
5. Keep this documentation synchronized with the actual codebase. If documentation and implementation disagree, inspect the code and tests, then correct the documentation rather than assuming.

## Important distinction

A schema, model, empty package, placeholder, or roadmap item is not a completed feature. Only describe a capability as implemented when there is working code and appropriate tests.
