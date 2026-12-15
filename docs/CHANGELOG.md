# Changelog — AI Career Agent

This changelog records implementation milestones. It is not a release promise. Features listed as planned are not considered shipped until their implementation and tests are present.

## Unreleased — 2026-12-15

### Development objective

Implement the first consolidated Candidate Intelligence capability as the foundation for future job matching and candidate-specific document generation.

### Implemented

- Added an authenticated Candidate Intelligence endpoint.
- Added response schemas for candidate profile, active preferences, resume evidence, GitHub evidence, and completeness indicators.
- Added a service to aggregate candidate-owned information.
- Included default resume metadata and parsed-content indicators.
- Included analyzed GitHub repository technology evidence and its interpretation caveat.
- Enforced user-scoped data retrieval.
- Added tests for authentication, response structure, new-candidate defaults, and cross-user isolation.
- No database migration was required.

### Principal files

- `backend/app/api/routes/candidate_intelligence.py`
- `backend/app/schemas/candidate_intelligence.py`
- `backend/app/services/candidate_intelligence_service.py`
- `backend/app/main.py`
- `backend/tests/test_candidate_intelligence.py`

### Verification

Latest reported full local test run: **120 passed, 4 warnings** on 15 December 2026.

The four warnings are deprecation warnings and did not cause test failures.

### Known limitations

- Candidate Intelligence is currently deterministic service-based aggregation, not an LLM-powered agent.
- Structured resume fact extraction is not yet implemented.
- Candidate evidence normalization for downstream job matching remains pending.
- Dedicated PostgreSQL integration testing remains pending.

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

### Known issues and limitations at this milestone

- The agent package (`backend/app/agents/`) was empty at this milestone. Candidate Intelligence was subsequently implemented as a deterministic service-based aggregation feature, not as an agent.
- Job-source connectors, scheduled scanning, normalization, matching/ranking services, and match APIs were not implemented at this milestone.
- Resume tailoring, cover-letter generation, document export, and candidate review workflow were not implemented.
- Telegram bot integration, notification delivery worker, and application tracker APIs/UI were not implemented.
- No working web frontend was present in the tracked repository snapshot.
- Resume parser does not OCR scanned/image-only PDFs.
- Resume storage is local filesystem-based; production object storage, malware scanning, and retention policy remain future work.
- PostgreSQL production-like integration tests are still needed in addition to SQLite-based tests.
- `.env.example` should be expanded to include every configurable resume and GitHub setting defined in `backend/app/core/config.py`.
- The full product has not been deployed or production-hardened.

### Pending work — suggested sequence

1. Review the current GitHub repository analysis output and define a normalized candidate evidence schema with source provenance and confidence.
2. Define job-source adapter contracts and implement one permitted source end-to-end, including pagination, normalization, deduplication, and scan-run records.
3. Implement user-specific matching and eligibility evaluation with explainable strengths and gaps.
4. Add document generation with strict fact grounding, versioning, review/edit flow, and PDF/DOCX export.
5. Implement notification preferences, Telegram delivery, retries, and user approval/skip actions.
6. Implement application tracking APIs and then the frontend experience.
7. Add PostgreSQL integration tests, operational logging/metrics, deployment configuration, and production security review.

### Breaking changes

- None recorded in this development snapshot.
