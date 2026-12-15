# Product Requirements — AI Career Agent

> **Status:** Living specification
> **Snapshot date:** 11 December 2026

## 1. Purpose

AI Career Agent is a multi-user platform that helps candidates discover relevant vacancies and manage job applications using their own career profiles, resumes, preferences, and optionally connected GitHub repositories.

This document separates the **implemented backend foundation** from the **target product behaviour**. A requirement marked Planned is a product objective, not a feature that can be assumed to exist in the current codebase.

## 2. Users and roles

### Candidate

A candidate can create and manage their own account, career profile, job preferences, resumes, GitHub connection, relevant job matches, generated documents, notifications, and application records as those modules are implemented.

### Platform operator

Operational administration, moderation, billing, and support tooling are not yet specified or implemented. Do not introduce an admin role or elevated access path without a separately reviewed requirement.

## 3. Functional requirements

Status legend: **Implemented** = present in the current backend; **Partial** = foundation exists but the complete workflow does not; **Planned** = not implemented.

### 3.1 Accounts and authentication

| ID | Requirement | Status |
|---|---|---|
| FR-AUTH-01 | A visitor can register with account details. | Implemented |
| FR-AUTH-02 | The system hashes passwords before persistence. | Implemented |
| FR-AUTH-03 | A registered user can log in and receive a signed bearer token. | Implemented |
| FR-AUTH-04 | Authenticated routes resolve the current active user from the bearer token. | Implemented |
| FR-AUTH-05 | User-owned resources must be isolated by authenticated user ID. | Implemented in current user-scoped services; must remain a release-wide invariant |
| FR-AUTH-06 | Email verification, password reset, MFA, and account recovery are supported. | Planned; not implemented |

### 3.2 Candidate profile

| ID | Requirement | Status |
|---|---|---|
| FR-PROFILE-01 | A user can read and update their candidate profile. | Implemented |
| FR-PROFILE-02 | The profile can store name, headline, summary, skills, experience level, experience duration, education, and preferred roles. | Implemented data model / API |
| FR-PROFILE-03 | The profile is associated with one application user. | Implemented |
| FR-PROFILE-04 | Profile data must be reusable across matching and document generation. | Planned integration |

### 3.3 Job preferences

| ID | Requirement | Status |
|---|---|---|
| FR-PREF-01 | A user can create and maintain multiple target-role preferences. | Implemented |
| FR-PREF-02 | A preference can include location, remote type, employment type, experience level, salary range, and currency. | Implemented |
| FR-PREF-03 | A user can list, update, and delete only their own preferences. | Implemented |
| FR-PREF-04 | Active preferences will drive discovery and matching. | Planned integration |

### 3.4 Resume management

| ID | Requirement | Status |
|---|---|---|
| FR-RESUME-01 | A user can upload PDF and DOCX resumes. | Implemented |
| FR-RESUME-02 | Uploads must be validated for allowed file type and configured size limit. | Implemented |
| FR-RESUME-03 | The system extracts readable text and stores the parsed content with resume metadata. | Implemented |
| FR-RESUME-04 | A user can list and delete their own resumes. | Implemented |
| FR-RESUME-05 | A user can set one of their resumes as the default resume. | Implemented |
| FR-RESUME-06 | The system supports OCR for scanned or image-only PDFs. | Planned; current parser rejects files with no selectable text |
| FR-RESUME-07 | The system structures extracted resume information into validated candidate facts. | Partial; extracted text is available, but a complete structured extraction pipeline is not implemented |
| FR-RESUME-08 | The system preserves source resume versions and must not silently overwrite a candidate's original file. | Data model foundation exists; complete version workflow is pending |

### 3.5 GitHub integration and project evidence

| ID | Requirement | Status |
|---|---|---|
| FR-GH-01 | An authenticated user can initiate GitHub OAuth. | Implemented |
| FR-GH-02 | OAuth callback state is time-limited and single-use. | Implemented |
| FR-GH-03 | GitHub access and refresh tokens are encrypted before persistence. | Implemented |
| FR-GH-04 | The application refreshes access tokens when possible and prompts reconnection when necessary. | Implemented |
| FR-GH-05 | A user can inspect connection status and disconnect their own GitHub account. | Implemented |
| FR-GH-06 | The system can synchronize repositories accessible to the connected GitHub user. | Implemented |
| FR-GH-07 | The system analyses repository languages, README content, and supported dependency manifests. | Implemented, rule-based |
| FR-GH-08 | Technology findings include evidence source and confidence where available. | Implemented in repository analysis output |
| FR-GH-09 | Repository evidence is combined with resume/profile data into a candidate evidence profile. | Planned |
| FR-GH-10 | Repository evidence must not be represented as verified employment, authorship, or proficiency without supporting evidence. | Required business rule |

### 3.5.1 Candidate Intelligence

| ID | Requirement | Status |
|---|---|---|
| FR-CI-01 | An authenticated candidate can retrieve a consolidated intelligence snapshot. | Implemented |
| FR-CI-02 | The snapshot combines profile data and active job preferences. | Implemented |
| FR-CI-03 | The snapshot includes the selected resume's metadata and parsing indicators. | Implemented |
| FR-CI-04 | The snapshot includes connected GitHub repository analysis and technology evidence. | Implemented |
| FR-CI-05 | The snapshot reports candidate data completeness. | Implemented |
| FR-CI-06 | Candidate intelligence data must remain isolated by authenticated user. | Implemented and tested |
| FR-CI-07 | Resume facts and repository evidence are converted into a validated, provenance-aware candidate evidence model for downstream matching. | Planned |
| FR-CI-08 | AI-based interpretation of candidate evidence is supported without inventing candidate facts. | Planned |

### 3.6 Job discovery

| ID | Requirement | Status |
|---|---|---|
| FR-JOB-01 | The system discovers vacancies from permitted public APIs, feeds, and employer ATS endpoints. | Planned |
| FR-JOB-02 | Every discovered job is normalized into a common job representation. | Planned |
| FR-JOB-03 | The system records its source and external identifier and deduplicates repeated postings. | Database model foundation exists; ingestion is not implemented |
| FR-JOB-04 | The system detects inactive, expired, or removed listings where source data permits. | Planned |
| FR-JOB-05 | Discovery respects source terms, rate limits, authentication requirements, and robots/access rules. | Required constraint |

Initial source candidates may include public job APIs and employer ATS feeds such as Greenhouse, Lever, and Ashby. Each source must be validated before integration. Do not implement unauthorized scraping of LinkedIn, Indeed, or other services that prohibit it.

### 3.7 Job matching and ranking

| ID | Requirement | Status |
|---|---|---|
| FR-MATCH-01 | Jobs are compared with each user's profile, resume evidence, preferences, and seniority. | Planned |
| FR-MATCH-02 | Location, country, remote eligibility, employment type, salary, and experience constraints are evaluated. | Planned |
| FR-MATCH-03 | A match includes a score plus an interpretable explanation of strengths, gaps, and constraints. | Planned |
| FR-MATCH-04 | Each user's match records are private to that user. | Database model foundation exists; matching service is not implemented |
| FR-MATCH-05 | The system must not rank a job as a strong fit solely because of keyword overlap. | Required business rule |

### 3.8 Application documents

| ID | Requirement | Status |
|---|---|---|
| FR-DOC-01 | The system can prepare a job-specific resume from candidate-confirmed facts. | Planned |
| FR-DOC-02 | The system can draft a job-specific cover letter. | Planned |
| FR-DOC-03 | Documents are versioned and linked to the relevant user and, where applicable, job match. | Database model foundation exists; generation workflow is not implemented |
| FR-DOC-04 | The system must not invent employers, job titles, dates, degrees, metrics, skills, or project outcomes. | Required business rule |
| FR-DOC-05 | Generated content must be reviewable and editable by the candidate before use. | Planned |
| FR-DOC-06 | Export to PDF and DOCX is supported. | Planned |

### 3.9 Notifications and application tracking

| ID | Requirement | Status |
|---|---|---|
| FR-NOTIFY-01 | Users can register notification channels and destinations. | Database model foundation exists; APIs are not implemented |
| FR-NOTIFY-02 | The system can send relevant job alerts through Telegram. | Planned |
| FR-NOTIFY-03 | Notifications record delivery status and errors. | Database model foundation exists |
| FR-NOTIFY-04 | A candidate can approve, skip, or save a suggested opportunity. | Planned |
| FR-APP-01 | A candidate can track an opportunity through an application lifecycle. | Database model foundation exists; API/UI is not implemented |
| FR-APP-02 | A candidate can record application date, status, and notes. | Database model foundation exists |
| FR-APP-03 | Approving an alert or generated document must not automatically submit an external job application. The candidate remains responsible for final review and submission unless a future, explicitly authorized integration is designed. | Required business rule |

## 4. Business logic and invariants

1. **Multi-user by design:** All candidate-owned records are scoped to a user. Never use a global candidate profile or a hard-coded person's data.
2. **Candidate facts are the source of truth:** Resume text, candidate-entered profile facts, and project evidence are inputs. Generated documents may reorganize or emphasize facts but cannot fabricate them.
3. **Evidence provenance:** Keep track of whether a skill or technology comes from the resume, candidate profile, repository language statistics, dependency manifest, README, or another source.
4. **Evidence confidence:** A dependency manifest is stronger evidence that a project uses a library than a casual README mention, but neither alone proves the candidate's individual proficiency.
5. **Job eligibility matters:** Matching must consider seniority, geography, work mode, employment type, and any candidate eligibility constraints, not just technical keywords.
6. **Candidate approval:** Alerts and generated materials are recommendations for the candidate to review. Do not silently apply to jobs.
7. **Data ownership:** Disconnecting a GitHub account removes the stored connection and its dependent repository records through the account relationship. It does not erase the candidate's entire platform account.
8. **Safe external access:** Respect provider authorization, rate limits, token expiry, source terms, and API failures.

## 5. Non-functional requirements

### Security and privacy

- Use HTTPS in deployed environments.
- Store only password hashes, never plaintext passwords.
- Sign and expire access tokens; validate them on protected endpoints.
- Encrypt third-party access and refresh tokens at rest.
- Never commit `.env`, live credentials, private keys, tokens, or uploaded resumes.
- Apply user-level ownership checks to every read, update, and delete operation.
- Validate file type, size, and storage paths; do not trust the supplied filename.
- Avoid logging personal resume content or secrets.

### Reliability and maintainability

- Use database migrations for schema changes.
- Use explicit API schemas and stable error responses.
- Handle external API errors, authentication failures, and rate limits without corrupting local state.
- Keep integrations replaceable behind service/provider boundaries.
- Make ingestion and notification work idempotent before adding scheduled execution.

### Performance and scalability

- Bound concurrent calls to external providers.
- Paginate external repository/job results.
- Add background workers only when asynchronous workloads are introduced and operationally configured.
- Add indexes based on measured query patterns.
- Do not introduce vector search or distributed infrastructure without a concrete retrieval/matching requirement.

### Observability

- Record job scan runs, processing status, and failures when the ingestion pipeline is built.
- Keep safe operational logs and avoid sensitive payloads.
- Add metrics for external source failures, token refreshes, queue depth, matching latency, and notification delivery as those features arrive.

## 6. Current constraints and limitations

- The project is backend-first. A working web frontend is not present in the tracked repository snapshot.
- The AI agent package exists locally but is empty; no LLM, agent orchestration, RAG, or semantic ranking workflow is implemented.
- Job database entities exist, but no live job source connector, scanner, normalizer, or matcher is implemented.
- The generated-document, notification, application, and scan-run tables are persistence foundations only; their full service/API workflows are pending.
- Resume text extraction supports selectable-text PDF and DOCX, not OCR.
- Resume files currently use configured local filesystem storage; production object storage, retention policy, and malware scanning are not implemented.
- PostgreSQL is the application database. Tests use an in-memory SQLite database, so PostgreSQL-specific behaviour still needs integration testing.
- No production deployment, billing, multi-factor authentication, email verification, or admin console is currently specified or implemented.
- The example environment file should be kept synchronized with the full settings model, including resume-storage and GitHub OAuth/token-encryption settings.

## 7. Acceptance criteria for future modules

A feature is not complete merely because a database table or placeholder file exists. A module is complete when it has:

1. A documented requirement and clear user-owned data boundaries.
2. Schemas and API contracts where applicable.
3. Service logic separated from route handlers.
4. Database migration(s) where schema changes are required.
5. Unit and API tests for success, invalid input, authorization, missing records, and external failures.
6. Error handling, logging, and configuration that do not expose secrets.
7. Updated architecture and changelog documentation.
