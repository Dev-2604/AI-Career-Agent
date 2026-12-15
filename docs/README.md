# AI Career Agent — Project Documentation

> **Project status:** Active development · Backend foundation in progress
> **Documentation snapshot:** 11 December 2026

## 1. Project overview

AI Career Agent is a planned multi-user career automation platform. A candidate creates an account, builds a career profile, uploads a resume, defines job preferences, and optionally connects a GitHub account. The platform is intended to use that candidate-owned information to discover relevant jobs, explain job fit, prepare truthful job-specific application documents, deliver alerts, and help the candidate track applications.

The product is designed for **many independent users**, not for one hard-coded candidate. Every user's profile, resumes, preferences, GitHub connection, matches, documents, and notifications must remain scoped to that user's account.

The current implementation is a backend-first foundation. Authentication, candidate profiles, job preferences, resume upload and text extraction, GitHub OAuth, and GitHub repository analysis are implemented. The job discovery, matching, AI document generation, Telegram notification, application-management, and frontend workflows remain future work unless explicitly marked otherwise below.

## 2. Product objectives

1. Give each candidate a reusable, structured career profile.
2. Interpret a candidate's resume and permitted GitHub project evidence without inventing skills or experience.
3. Discover job opportunities from permitted public APIs, feeds, and employer ATS sources.
4. Match jobs against role, skills, seniority, location, work mode, and other candidate preferences.
5. Generate job-specific resumes and cover letters while preserving factual accuracy and candidate approval.
6. Notify candidates about relevant opportunities and let them review, approve, or skip recommendations.
7. Provide application tracking without submitting applications to third-party websites on the candidate's behalf by default.

## 3. Main feature status

| Area | Current status | Notes |
|---|---|---|
| User registration and login | Implemented | Password hashing and JWT bearer authentication |
| Candidate profile | Implemented | Authenticated profile read/update |
| Job preferences | Implemented | Multiple preferences per user; create, list, update, delete |
| Resume management | Implemented, foundation | PDF/DOCX upload, text extraction, list, set default, delete |
| GitHub OAuth | Implemented | One-time state validation, token storage, refresh lifecycle, disconnect |
| GitHub repository analysis | Implemented, rule-based | Language, README, and dependency-manifest evidence |
| Candidate Intelligence | Implemented | Authenticated snapshot combining candidate profile, active preferences, default resume metadata, and GitHub repository evidence |
| Job source ingestion | Not implemented | No source connectors or scheduled discovery pipeline yet |
| Job matching / ranking | Not implemented | Database entities exist; matching service/agent is future work |
| Tailored resume / cover letter generation | Not implemented | Document table exists; generation pipeline and APIs are future work |
| Telegram notifications | Not implemented | Notification entities exist; bot integration and delivery worker are future work |
| Application tracker API/UI | Not implemented | Application entity exists; lifecycle API and UI are future work |
| Web frontend | Not implemented in the tracked repository snapshot | Backend-first development |

## 4. Current technology stack

- **Language:** Python 3.13 in the current development environment.
- **API:** FastAPI, Uvicorn, Pydantic v2.
- **Persistence:** SQLAlchemy 2.x, PostgreSQL, Psycopg 3.
- **Schema migrations:** Alembic.
- **Authentication:** JWT (HS256), `pwdlib` password hashing.
- **Resume parsing:** `pypdf` for text-based PDF files and `python-docx` for DOCX files.
- **GitHub integration:** GitHub OAuth and REST API through `httpx`.
- **GitHub token protection:** Fernet encryption using a configured application key.
- **Testing:** pytest, FastAPI `TestClient`, and SQLite in-memory test databases.

The pinned root `requirements.txt` is the current development environment's package snapshot. `backend/requirements.txt` is also present as a smaller, unpinned backend dependency list. Keep both files aligned when dependencies change.

## 5. Current backend capabilities

### Authentication and user accounts

- Register a user and initialize a candidate profile.
- Log in and receive a signed access token.
- Read the authenticated account through `/api/v1/auth/me`.
- Protect user-specific endpoints through the shared current-user dependency.

### Candidate profile and job preferences

- Read and update the candidate profile.
- Create, list, update, and delete job preferences.
- A job preference can describe a target role, country, city, remote type, employment type, experience level, salary range, and currency.

### Candidate Intelligence

- Retrieve a consolidated candidate intelligence snapshot through `GET /api/v1/candidate-intelligence/`.
- Combine candidate profile information, active job preferences, selected resume metadata, and analyzed GitHub repository evidence.
- Include completeness indicators for the candidate's available information.
- Scope all candidate data to the authenticated user.
- Preserve the distinction between repository technology signals and verified personal proficiency.

This is a deterministic backend aggregation service, not an LLM-powered agent. Resume structured extraction and AI-based candidate interpretation remain future work.

### Resumes

- Upload PDF and DOCX resumes.
- Enforce the configured file-size and extension limits.
- Extract selectable text from PDF pages and paragraphs/tables from DOCX files.
- Store resume metadata and extracted text in the database; store the file under the configured resume storage directory.
- List, select a default resume, and delete a resume.
- Scanned/image-only PDFs are not OCR-processed; they are rejected when no selectable text is found.

### GitHub

- Start an authenticated OAuth connection and process the callback.
- Persist one GitHub connection per application user.
- Store access and refresh tokens encrypted.
- Refresh expiring access tokens when possible and require reconnection when refresh authorization is no longer valid.
- Disconnect a GitHub account locally even if remote revocation cannot be completed.
- Synchronize repositories visible to the connected user, including owned, collaborator, and organization-member repositories.
- Inspect repository languages, README content, and supported dependency manifests; create categorized technology evidence with confidence and source information.

GitHub repository evidence indicates that a technology appears in repository metadata or source artefacts. It does **not** independently prove that the account owner personally authored the code or has professional-level proficiency. Downstream matching and document generation must preserve that distinction.

## 6. Documentation index

| Document | Purpose |
|---|---|
| [REQUIREMENTS.md](REQUIREMENTS.md) | Product requirements, business rules, current scope, constraints, and future scope |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Existing system design, backend layout, database entities, APIs, integrations, and data flows |
| [DEVELOPMENT.md](DEVELOPMENT.md) | Coding conventions, test expectations, security rules, and AI coding-agent workflow |
| [CHANGELOG.md](CHANGELOG.md) | Development milestones, implemented work, known limitations, and pending tasks |
| [AGENTS.md](../AGENTS.md) | Root-level entry point for AI coding agents |

## 7. Running the current backend

From the repository root, with the virtual environment activated and local environment variables configured:

```powershell
uvicorn app.main:app --reload --app-dir backend
```

The API root returns a welcome response and links to the health endpoint and interactive API docs. During local development, FastAPI's OpenAPI UI is available at `/docs`.

Run the test suite from the repository root:

```powershell
pytest -q
```

The latest reported full local test run on 15 December 2026: **120 passed, 4 warnings**. This is a record of the reported local run, not a claim that every future change has been tested.

## 8. Current development principles

- Build a general-purpose, multi-user product. Never hard-code a single candidate's identity, resume, GitHub account, target role, or location.
- Treat user-provided resume content and GitHub repository signals as evidence, not permission to fabricate experience or expertise.
- Keep personal data and connected-account data isolated by authenticated user ID.
- Keep route handlers thin; place business logic in services and validate API contracts with Pydantic schemas.
- Add tests for new behaviour and regression tests for bugs.
- Update the architecture and changelog when implementation changes materially.
- Read the root `AGENTS.md` and the relevant documents before changing code.
