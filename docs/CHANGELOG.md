# Changelog — AI Career Agent

This changelog records implementation milestones. It is not a release promise. Features listed as planned are not considered shipped until their implementation and tests are present.

## Unreleased — 2026-12-11

### Development objective

Establish a secure, reusable backend foundation for a general-purpose, multi-user AI career platform and document the actual implementation before extending the system.

### Implemented

- FastAPI application bootstrap with configurable API prefix and CORS.
- Health and database connectivity endpoints.
- User registration, password hashing, JWT login, and current-user authentication.
- Candidate profile creation/read/update.
- User-owned job preference create/list/update/delete workflows.
- Resume upload, extension and size validation, local storage, selectable-text PDF and DOCX extraction, listing, default selection, and deletion.
- GitHub OAuth connect/callback/status/disconnect flow.
- Persisted, expiring, one-time GitHub OAuth state with hashed nonce validation.
- Encrypted GitHub access and refresh token persistence, expiry tracking, refresh handling, and local disconnect behaviour.
- GitHub repository synchronization for repositories available to the connected GitHub user.
- Rule-based repository technology analysis using language statistics, README signals, and supported dependency manifests, with categories and evidence metadata.
- Alembic migration history for the initial schema, GitHub token lifecycle fields, and one-time OAuth state table.
- Automated backend test coverage. Latest full local run reported **116 passed, 4 warnings** on 11 December 2026.

### Principal files and areas involved

- `backend/app/main.py`
- `backend/app/api/routes/`
- `backend/app/core/config.py`
- `backend/app/core/security.py`
- `backend/app/db/`
- `backend/app/models/entities.py`
- `backend/app/schemas/`
- `backend/app/services/`
- `backend/migrations/`
- `backend/tests/`
- `alembic.ini`, `pytest.ini`, `.env.example`, and dependency manifests

### Documentation added in this milestone

- `AGENTS.md`
- `docs/README.md`
- `docs/REQUIREMENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/DEVELOPMENT.md`
- `docs/CHANGELOG.md`

### Known issues and limitations

- The agent package (`backend/app/agents/`) is currently empty; no candidate intelligence or orchestration agent is implemented.
- Job-source connectors, scheduled scanning, normalization, matching/ranking services, and match APIs are not implemented.
- Resume tailoring, cover-letter generation, document export, and candidate review workflow are not implemented.
- Telegram bot integration, notification delivery worker, and application tracker APIs/UI are not implemented.
- No working web frontend is present in the tracked repository snapshot.
- Resume parser does not OCR scanned/image-only PDFs.
- Resume storage is local filesystem-based; production object storage, malware scanning, and retention policy remain future work.
- PostgreSQL production-like integration tests are still needed in addition to SQLite-based tests.
- `.env.example` should be expanded to include every configurable resume and GitHub setting defined in `backend/app/core/config.py`.
- The full product has not been deployed or production-hardened.

### Pending work — suggested sequence

1. Review the current GitHub repository analysis output and define a normalized candidate evidence schema with source provenance and confidence.
2. Add a candidate intelligence service/agent that combines resume facts, profile data, and GitHub evidence without treating repository signals as verified personal skills.
3. Define job-source adapter contracts and implement one permitted source end-to-end, including pagination, normalization, deduplication, and scan-run records.
4. Implement user-specific matching and eligibility evaluation with explainable strengths and gaps.
5. Add document generation with strict fact grounding, versioning, review/edit flow, and PDF/DOCX export.
6. Implement notification preferences, Telegram delivery, retries, and user approval/skip actions.
7. Implement application tracking APIs and then the frontend experience.
8. Add PostgreSQL integration tests, operational logging/metrics, deployment configuration, and production security review.

### Breaking changes

- None recorded in this development snapshot.
