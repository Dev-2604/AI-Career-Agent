# Technical Architecture — AI Career Agent

> **Architecture snapshot:** 11 December 2026
> **Current implementation focus:** Python backend foundation

## 1. Architecture summary

The current system is a modular FastAPI backend backed by PostgreSQL. It uses SQLAlchemy models and services, Pydantic request/response schemas, Alembic migrations, and provider-specific service code for GitHub and resume handling.

The intended product architecture is multi-user and workflow-oriented:

```mermaid
flowchart TD
    C[Candidate] --> API[FastAPI REST API]
    API --> AUTH[Authentication and User Scope]
    API --> PROFILE[Profile, Preferences, Resume Services]
    API --> GH[GitHub OAuth and Repository Analysis]
    API --> DB[(PostgreSQL)]
    PROFILE --> DB
    GH --> DB
    API -. future .-> JOBS[Job Source Connectors]
    JOBS -. future .-> MATCH[Matching and Ranking]
    MATCH -. future .-> DOCS[Resume and Cover Letter Generation]
    MATCH -. future .-> ALERTS[Telegram and Other Notifications]
    DOCS -. future .-> DB
    ALERTS -. future .-> DB
    DB -. future .-> TRACKER[Application Tracker]
```

Solid connections represent implemented backend responsibilities. Dashed connections represent planned capabilities, not working modules.

## 2. Technology architecture

| Layer | Current technology | Responsibility |
|---|---|---|
| HTTP API | FastAPI, Uvicorn | Routing, dependency injection, OpenAPI |
| Validation | Pydantic v2 | Request and response contracts |
| Business services | Python service modules | Authentication, resume workflow, preferences, GitHub processing |
| ORM | SQLAlchemy 2.x | Database mapping and queries |
| Database | PostgreSQL via Psycopg 3 | Persistent application data |
| Migrations | Alembic | Versioned database schema evolution |
| Authentication | JWT HS256, `pwdlib` | Password verification and bearer access tokens |
| File parsing | `pypdf`, `python-docx` | Text extraction from supported resumes |
| External HTTP | `httpx` | GitHub OAuth and REST requests |
| Token encryption | Fernet (`cryptography`) | Encrypt GitHub access and refresh tokens |
| Automated tests | pytest, FastAPI TestClient, SQLite | Unit/API tests and isolated database fixtures |

Not currently present as implemented infrastructure: frontend framework, Redis, Celery, Docker deployment, pgvector, LLM provider, LangChain/LangGraph, Telegram Bot API, or scheduled workers.

## 3. Repository layout

The tracked repository currently has this core structure (documentation files are being added under `docs/` and `AGENTS.md` at the root):

```text
AI-Career-Agent/
├── AGENTS.md                    # AI coding-agent entry point
├── docs/
│   ├── README.md                # Documentation overview
│   ├── REQUIREMENTS.md          # Product requirements and scope
│   ├── ARCHITECTURE.md          # System architecture
│   ├── DEVELOPMENT.md           # Development and agent rules
│   └── CHANGELOG.md             # Development history
├── backend/
│   ├── app/
│   │   ├── api/routes/          # FastAPI route modules
│   │   ├── core/                # Settings and security
│   │   ├── db/                  # Declarative base and DB session
│   │   ├── models/              # SQLAlchemy entities
│   │   ├── schemas/             # Pydantic schemas
│   │   ├── services/            # Business logic and integrations
│   │   └── main.py              # FastAPI application assembly
│   ├── migrations/              # Alembic environment and revisions
│   ├── tests/                   # Backend test suite
│   └── requirements.txt         # Backend dependency list
├── .env.example                 # Example environment configuration
├── .gitignore
├── alembic.ini                  # Alembic configuration
├── pytest.ini                   # Test discovery and Python path
├── requirements.txt             # Pinned development dependency snapshot
├── LICENSE
└── README.md
```

`backend/app/agents/` is present in the current local development tree but is empty. Do not assume that an agent implementation exists. GitHub API processing currently lives in the service layer.

## 4. Backend component responsibilities

### `backend/app/main.py`

Creates the FastAPI application, configures CORS from settings, exposes root metadata, and mounts routers under the configured API prefix (currently `/api/v1`).

### `backend/app/api/routes/`

Route modules currently present:

| Module | Responsibility |
|---|---|
| `health.py` | Basic application health check |
| `database.py` | Database connectivity check |
| `auth.py` | Registration, login, current-user endpoint |
| `profile.py` | Candidate profile read and update |
| `job_preferences.py` | Preference CRUD |
| `resumes.py` | Resume upload, list, default selection, deletion |
| `github.py` | GitHub connect, callback, status, disconnect |
| `github_repositories.py` | Repository sync and list |

Routes should handle HTTP concerns: parse inputs, inject dependencies, invoke services, map expected exceptions to HTTP responses, and serialize response schemas.

### `backend/app/core/`

- `config.py`: environment-backed settings, database URL construction, API configuration, resume settings, GitHub OAuth settings, token-encryption key.
- `security.py`: password hashing/verification, JWT creation/decoding, and current-user dependency.

### `backend/app/db/`

- `base.py`: SQLAlchemy declarative base and model registration.
- `session.py`: PostgreSQL engine, `SessionLocal`, and FastAPI database dependency.

### `backend/app/models/`

`entities.py` contains the SQLAlchemy data model. `Base.metadata` is imported through `backend/app/db/base.py` so models are registered for migrations and tests.

### `backend/app/schemas/`

Pydantic input/output models for authentication, profiles, job preferences, resumes, GitHub connection, and GitHub repositories.

### `backend/app/services/`

Business logic currently includes authentication, profiles, job preferences, resume parsing/storage/lifecycle, GitHub OAuth, GitHub account/token lifecycle, token encryption, and repository analysis/synchronization.

### Candidate Intelligence

Candidate Intelligence is implemented as a deterministic aggregation service.

| Component | File | Responsibility |
|---|---|---|
| API route | `backend/app/api/routes/candidate_intelligence.py` | Authenticated snapshot endpoint |
| Pydantic schemas | `backend/app/schemas/candidate_intelligence.py` | Snapshot response contracts |
| Service | `backend/app/services/candidate_intelligence_service.py` | Collect and combine user-owned candidate data |
| Tests | `backend/tests/test_candidate_intelligence.py` | Authentication, response structure, empty data, and tenant isolation |

Endpoint:

`GET /api/v1/candidate-intelligence/`

The service combines:
- Candidate profile.
- Active job preferences.
- Default resume metadata and parsed-content indicators.
- GitHub account status and analyzed repository evidence.
- Completeness indicators and snapshot generation timestamp.

The route obtains the user from the shared authentication dependency. Database queries are scoped through the authenticated user ID or the user's GitHub account ownership relationship.

No database migration is required for this aggregation feature. It does not currently perform LLM-based interpretation or structured resume extraction.

## 5. Database design

The current model defines the following tables:

| Table | Purpose | Key ownership / relationships |
|---|---|---|
| `users` | Platform user account and authentication state | Root user record |
| `candidate_profiles` | One candidate profile per user | Unique FK to `users` |
| `job_preferences` | Target roles and search constraints | FK to `users`; multiple rows per user |
| `resumes` | Uploaded resume metadata, file path, and parsed text | FK to `users` |
| `github_accounts` | Connected GitHub identity and encrypted tokens | Unique FK to `users` |
| `github_oauth_states` | Expiring, single-use OAuth state records | FK to `users` |
| `github_repositories` | Repository metadata and analysis evidence | FK to `github_accounts`; unique account/repository URL |
| `jobs` | Canonical normalized job records | Global job records, deduplicated by canonical key |
| `job_sources` | Source-specific job identifiers and source URLs | FK to `jobs`; unique source/external ID |
| `job_matches` | User-specific evaluation of a job | FK to `users` and `jobs`; unique user/job |
| `generated_documents` | User-owned generated-document metadata and versions | FK to `users`; optional FK to `job_matches` |
| `applications` | User's application status, date, and notes | FK to `users` and `jobs`; unique user/job |
| `notification_channels` | User notification destinations | FK to `users`; unique user/channel/destination |
| `notifications` | Notification delivery status and error data | FK to `users`; optional FK to `job_matches` |
| `scan_runs` | Job-source scan execution status and counts | Source-level scan record |

### Ownership boundaries

- Candidate profiles, preferences, resumes, GitHub accounts, job matches, documents, applications, notification channels, and notifications are user-owned.
- GitHub repositories are scoped through the user's GitHub account (`github_repositories.account_id` → `github_accounts.user_id`).
- Jobs and job-source records are intended to be shared normalized vacancy data; a user's evaluation is stored separately in `job_matches`.
- User-owned service queries must filter by the authenticated user ID, not merely by a resource UUID.

### Migrations

The current Alembic revision chain is:

1. `9b5c6c373008_create_initial_database_schema.py` — initial application tables.
2. `a0c5ad0e5ef3_add_github_token_lifecycle_fields.py` — GitHub user ID, encrypted refresh token, and token expiry fields.
3. `895f5b100332_add_one_time_github_oauth_states.py` — persisted one-time OAuth state records.

Use Alembic for future schema changes. Do not rely on `Base.metadata.create_all()` outside isolated tests.

## 6. API structure

All API routes use the configured prefix, currently `/api/v1`.

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| GET | `/` | No | API welcome response (root, outside `/api/v1`) |
| GET | `/api/v1/health` | No | Application health |
| GET | `/api/v1/database` | No | Database connectivity |
| POST | `/api/v1/auth/register` | No | Register account |
| POST | `/api/v1/auth/login` | No | Authenticate and issue token |
| GET | `/api/v1/auth/me` | Yes | Current account |
| GET | `/api/v1/profile/me` | Yes | Read candidate profile |
| PATCH | `/api/v1/profile/me` | Yes | Update candidate profile |
| GET | `/api/v1/job-preferences/` | Yes | List preferences |
| POST | `/api/v1/job-preferences/` | Yes | Create preference |
| PATCH | `/api/v1/job-preferences/{preference_id}` | Yes | Update preference |
| DELETE | `/api/v1/job-preferences/{preference_id}` | Yes | Delete preference |
| POST | `/api/v1/resumes/upload` | Yes | Upload and parse resume |
| GET | `/api/v1/resumes/` | Yes | List resumes |
| PATCH | `/api/v1/resumes/{resume_id}/default` | Yes | Set default resume |
| DELETE | `/api/v1/resumes/{resume_id}` | Yes | Delete resume |
| GET | `/api/v1/github/connect` | Yes | Create OAuth state and authorization URL |
| GET | `/api/v1/github/callback` | No (OAuth callback) | Complete GitHub OAuth flow |
| GET | `/api/v1/github/status` | Yes | Read GitHub connection status |
| DELETE | `/api/v1/github/disconnect` | Yes | Disconnect GitHub account |
| POST | `/api/v1/github/repositories/sync` | Yes | Synchronize and analyse repositories |
| GET | `/api/v1/github/repositories` | Yes | List the user's analysed repositories |
| GET | `/api/v1/candidate-intelligence/` | Yes | Retrieve the authenticated candidate's consolidated intelligence snapshot |

The FastAPI OpenAPI document is generated from route declarations. Keep this table synchronized when endpoints are added, removed, or changed.

## 7. Data flows

### 7.1 Registration and authenticated API request

1. Client posts registration details to `/auth/register`.
2. Authentication service hashes the password and creates the user/profile.
3. Client logs in and receives an HS256 JWT.
4. Client sends the token as `Authorization: Bearer <token>`.
5. `get_current_user` validates the token and loads the active user.
6. User-owned routes pass the authenticated user's ID into services.

### 7.2 Resume upload

1. Authenticated client uploads a PDF or DOCX file.
2. Storage service validates the extension/size and writes it under the configured resume storage directory.
3. Parser extracts selectable text from the file.
4. Resume service persists metadata, storage path, and parsed text against the authenticated user.
5. If parsing or database persistence fails, the transaction is rolled back and the stored file is removed.

### 7.3 GitHub connection

1. Authenticated client calls `/github/connect`.
2. OAuth service creates a short-lived JWT state and persists a hash of its random nonce.
3. User authorizes the application on GitHub.
4. Callback validates and atomically consumes the state record, exchanges the code, retrieves the GitHub identity, and saves encrypted token material.
5. Access tokens are refreshed using the encrypted refresh token when required.
6. Disconnect attempts remote revocation but deletes the local connection even when remote revocation fails.

### 7.4 GitHub repository analysis

1. Authenticated user triggers `/github/repositories/sync`.
2. Service resolves that user's GitHub account and valid access token.
3. Service paginates repositories available to the connected account.
4. Repository enrichment reads language statistics, README content, and supported dependency manifests, with bounded concurrency.
5. Rule-based analysis records technology categories, evidence source, confidence, and repository metadata.
6. Results are upserted under the connected GitHub account.
7. `/github/repositories` returns only repositories belonging to the current user's connection.

### 7.5 Intended future job lifecycle

```mermaid
flowchart TD
    A[Candidate profile and preferences] --> B[Scheduled or manual discovery]
    B --> C[Source adapters]
    C --> D[Normalize and deduplicate jobs]
    D --> E[Eligibility filters]
    E --> F[Candidate/job evaluation]
    F --> G[Persist match and explanation]
    G --> H[Generate draft documents]
    G --> I[Send candidate alert]
    H --> J[Candidate reviews and edits]
    I --> K[Candidate approves or skips]
    J --> L[Candidate applies manually]
    K --> L
    L --> M[Application tracking]
```

This future flow is a design target only. Its source adapters, evaluator, generation pipeline, alert worker, and tracker endpoints have not yet been implemented.

## 8. Third-party integrations

### GitHub

Implemented using GitHub OAuth and REST endpoints. The application stores encrypted access/refresh tokens, expiry timestamps, a GitHub user ID and username, and repository analysis output. Keep OAuth client credentials and the Fernet key in environment configuration.

### PostgreSQL

Primary persistent database, accessed through SQLAlchemy and Psycopg. Local automated tests currently use SQLite in-memory fixtures for isolation.

### Future integrations

- Public job APIs and employer ATS feeds (provider-by-provider verification required).
- Telegram Bot API for notifications.
- An LLM provider for candidate evidence summarization, match explanations, and document drafting.
- Optional background queue/scheduler for repeatable job scanning and notification delivery.

These are not currently active integrations. Avoid presenting them as implemented in the product until code, configuration, tests, and documentation exist.

## 9. Configuration and secrets

Settings are defined in `backend/app/core/config.py` and loaded from environment variables / `.env`.

Important setting groups:

- App/API: `APP_NAME`, `ENVIRONMENT`, `API_V1_PREFIX`.
- Auth: `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`.
- Database: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`.
- Frontend/CORS: `FRONTEND_URL`, `CORS_ORIGINS`.
- Resume storage: `RESUME_STORAGE_DIR`, `MAX_RESUME_SIZE_MB`, `ALLOWED_RESUME_EXTENSIONS`.
- GitHub OAuth: `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_REDIRECT_URI`.
- GitHub encryption: `GITHUB_TOKEN_ENCRYPTION_KEY`.

Never place actual credentials in documentation, source code, commits, logs, screenshots, or test fixtures. Keep `.env.example` representative of all settings and use placeholders only.
