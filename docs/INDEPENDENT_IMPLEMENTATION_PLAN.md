# CampusHelpAI — Independent Full-Stack Implementation Plan

**Owner & Author:** Tanmay (`TANTHETA7` · `kumartanmay344@gmail.com`)  
**Repository:** `https://github.com/TANTHETA7/CampusHelpAI`  
**Phase:** Phase 0 — Safe Baseline & Architecture Blueprint  
**Baseline Commit:** `fad73a44ee502fd5a3fee1d1f17aefe16be4e5ad` (`backup/frontend-baseline`)

---

## 1. Clean-Room Baseline & Ownership Principles

- The `main` branch starts from the verified frontend-only commit `fad73a4` on `TANTHETA7/CampusHelpAI`, preserved on `backup/frontend-baseline`.
- All backend, RAG, multi-agent orchestration, database migrations, authentication, documentation, fixtures, and test suites will be designed and implemented independently from scratch.
- No implementation files, prompts, workflows, schemas, fixtures, or documentation are copied from any external or previously inherited repository.
- Existing frontend modules (`streamlit_app.py`, `.streamlit/config.toml`, `frontend/**`) remain untouched during Phase 0 and will only be integrated in Phase 5 after backend, RAG, orchestration, and approval workflows are tested.

---

## 2. Existing Frontend Inventory

Current tracked files at `fad73a4` (`15` files total):

| File | Purpose | Notes for Phase 5 Integration |
|---|---|---|
| `streamlit_app.py` | Shell, sidebar navigation, health polling, page routing | Add authenticated session bar / login gate while keeping 4-view navigation & Notion dark shell |
| `.streamlit/config.toml` | Streamlit dark theme base (`#191919` / `#202020` / `#E6E6E6`) | Preserve unchanged |
| `frontend/__init__.py` | Package marker | Preserve unchanged |
| `frontend/styles.py` | Notion-inspired dark CSS, responsive grids, badges, callouts | Preserve palette & layout; add minimal auth form / pagination styling only if needed |
| `frontend/components.py` | Metric cards, callouts, citations, RAG passages, A2A/specialist panels | Map cleanly to new backend response schema (supported facts, conflicts, missing evidence, provenance) |
| `frontend/api_client.py` | HTTP client (`APP_API_URL`, health checks, enquiry, decision, verify) | Extend with JWT bearer auth, tenant context, token refresh/logout, and updated v1 endpoints |
| `frontend/views/student.py` | Student Enquiries submission & result rendering | Require authenticated student/staff session; attach bearer token |
| `frontend/views/history.py` | My Enquiries list, search/filter, ID inspection | Scope automatically to authenticated user/tenant via backend API |
| `frontend/views/staff.py` | Staff Review Desk queue, 2-step confirmation, IMAP verification | Gate to `staff`/`admin` role; display duplicate-protection & audit metadata |
| `frontend/views/knowledge.py` | Knowledge & Evidence document & citation browser | Connect to backend `GET /api/v1/documents` instead of requiring local `docs/` files |
| `requirements.txt` | Frontend deps (`streamlit`, `requests`, `python-dotenv`) | Expand cleanly in Phase 1 with verified backend/RAG/test dependencies |
| `.env.example` | Frontend URL placeholders | Expand in Phase 1/8 for PostgreSQL, JWT, Ollama, SMTP/IMAP, CORS |
| `.gitignore` | Ignores `.env`, `.venv/`, caches, local data | Keep sensitive files and local DB/artifacts excluded |
| `README.md` | Frontend-only README | Replace in Phase 6 with independent full-stack documentation |

---

## 3. Third-Party Dependency & License Audit

### Currently Published Frontend Dependencies (Verified via Installed Metadata)
| Package | Version Spec | License | Usage |
|---|---|---|---|
| `streamlit` | `>=1.41.0,<2.0.0` | `Apache-2.0` | Interactive workspace UI |
| `requests` | `>=2.32.0,<3.0.0` | `Apache-2.0` | Sync HTTP calls from Streamlit client |
| `python-dotenv` | `>=1.0.1,<2.0.0` | `BSD-3-Clause` | Local `.env` loading |

### Planned Backend, RAG & Testing Dependencies (To Verify on Install in Phase 1/7)
| Category | Planned Package | Expected License | Purpose |
|---|---|---|---|
| Web API & Validation | `fastapi`, `pydantic`, `pydantic-settings`, `uvicorn[standard]` | `MIT` / `BSD-3-Clause` | REST API, typed schemas, ASGI server |
| Persistence & Migrations | `sqlalchemy`, `alembic`, `psycopg[binary]`, `pgvector` | `MIT` / `LGPL-3.0-or-later` | ORM, PostgreSQL driver, vector column support, migrations |
| Security & Auth | `pyjwt`, `pwdlib[argon2]` or `argon2-cffi`, `slowapi` | `MIT` | JWT signing, Argon2id password hashing, rate limiting |
| Document Parsing & HTTP | `pypdf`, `httpx` | `BSD-3-Clause` | PDF extraction, async Ollama & service HTTP calls |
| Testing & Security Audits | `pytest`, `pytest-asyncio`, `ruff`, `pip-audit` | `MIT` / `Apache-2.0` | Automated tests, linting, CVE scanning |

*Policy:* No GPL-licensed runtime dependencies will be introduced. Exact package versions and license metadata will be verified via `importlib.metadata` and `pip-audit` after creating the Phase 1 Python 3.11 virtual environment.

---

## 4. Proposed System Architecture

```text
+-----------------------------------------------------------------------+
|                    Streamlit Frontend (Notion Dark)                   |
|   Auth Session  |  Student Enquiries  |  My Enquiries  |  Staff Desk  |
+-----------------------------------+-----------------------------------+
                                    | HTTPS / JSON + Bearer JWT
                                    v
+-----------------------------------------------------------------------+
|                        FastAPI Application Tier                       |
|  Security Middleware (Headers, CORS, Rate Limit)                      |
|  Auth & RBAC Dependencies (JWT + Organization Tenant Isolation)       |
|  Routers: /auth, /enquiries, /reviews, /documents, /audit, /health    |
+-------+---------------------------+---------------------------+-------+
        |                           |                           |
        v                           v                           v
+---------------+       +-----------------------+       +---------------+
|  PostgreSQL   |       |  Multi-Agent Engine   |       | Email Service |
|  + pgvector   |       |  (6 Typed Agents +    |       | SMTP + IMAP   |
|  + Alembic    |       |   Provenance Tracker) |       | Verification  |
+---------------+       +-----------+-----------+       +---------------+
                                    |
                                    v
                        +-----------------------+
                        |  Independent RAG      |
                        |  Ollama Embeddings    |
                        |  (nomic-embed-text) + |
                        |  Generation           |
                        |  (llama3.1:8b)        |
                        +-----------------------+
```

### Core Architectural Principles
1. **Strict Tenant & Role Isolation:** Every query, document, enquiry, review decision, and audit record belongs to an `organization_id`. Students can only read/submit within their own account and organization; staff/admins can review enquiries within their organization.
2. **Evidence-Grounded AI with Mandatory Human Gate:** AI drafts never carry official decision authority. Responses with missing evidence, policy conflicts, low verification confidence, or agent errors are automatically locked into `pending_human_review`.
3. **Immutable Auditability:** Every authentication event, enquiry submission, agent execution step, approval/rejection decision, and email delivery check writes an append-only `audit_events` row.

---

## 5. Component Ownership & Phased Implementation Plan

All new code lives under `backend/`, `alembic/`, `tests/`, `docs/`, and `deploy/` authored solely by Tanmay:

| Phase | Deliverables | Key Modules |
|---|---|---|
| **Phase 0** | Safe baseline, backup branch, dependency/env audit, architecture plan | `docs/INDEPENDENT_IMPLEMENTATION_PLAN.md` |
| **Phase 1** | Core FastAPI backend, settings, PostgreSQL + pgvector models, Alembic migrations, Auth, RBAC, Tenant Isolation, Audit log, Rate limiting, Security headers | `backend/core/`, `backend/db/`, `backend/models/`, `backend/schemas/`, `backend/api/v1/`, `alembic/` |
| **Phase 2** | Independent RAG pipeline: PDF/Markdown ingestion, cleaning, chunking, Ollama `nomic-embed-text` embeddings, pgvector + lexical hybrid retrieval, metadata filtering, citations, scoring, retrieval eval harness | `backend/rag/` |
| **Phase 3** | Independent 6-agent orchestration engine with typed message envelopes, state machine, retries, timeouts, error handling, provenance persistence | `backend/agents/` |
| **Phase 4** | Human approval eligibility evaluator, mandatory escalation rules, staff approve/reject API, idempotency keys, immutable audit events, SMTP dispatch & IMAP verification | `backend/workflows/`, `backend/services/email.py` |
| **Phase 5** | Connect existing Streamlit Notion-dark frontend (`api_client.py`, views) to v1 authenticated API while preserving visual design & interactions | `frontend/`, `streamlit_app.py` |
| **Phase 6** | Full independent documentation suite (`README.md`, `ARCHITECTURE.md`, `API_REFERENCE.md`, `DATABASE_DESIGN.md`, `SECURITY.md`, `DEVELOPMENT.md`, `DEPLOYMENT.md`, `TESTING.md`) | `README.md`, `docs/*.md` |
| **Phase 7** | Unit, integration, auth/RBAC/tenant-isolation, RAG metric eval (precision, recall, citation accuracy, faithfulness), agent failure/retry tests, frontend `AppTest` integration | `tests/`, `tests/fixtures/` |
| **Phase 8** | Structured JSON logging, `/health` & `/ready`, Docker Compose (`api`, `frontend`, `postgres` with `pgvector`), env validation, `pip-audit`, security tests, backup/recovery runbook | `Dockerfile*`, `docker-compose.yml`, `docs/DEPLOYMENT.md` |
| **Phase 9** | Final pre-publication checks, license/secret scan, clean tagged commit history on `TANTHETA7/CampusHelpAI` `main` | GitHub `origin/main` |

---

## 6. Database Schema Plan (PostgreSQL + `pgvector`)

All tables use `UUID` primary keys, UTC timestamps (`TIMESTAMPTZ`), and `organization_id` foreign keys for tenant isolation:

1. **`organizations`**: `id`, `slug` (unique), `name`, `is_active`, `created_at`.
2. **`users`**: `id`, `organization_id` (FK), `email` (unique per org `(organization_id, email)`), `full_name`, `password_hash` (Argon2id), `role` (`student` | `staff` | `admin`), `is_active`, `created_at`.
3. **`refresh_tokens`**: `id`, `user_id` (FK), `token_hash` (SHA-256), `expires_at`, `revoked_at`, `created_at`.
4. **`policy_documents`**: `id`, `organization_id` (FK), `title`, `source_filename`, `doc_type` (`markdown` | `pdf`), `policy_domain`, `effective_date`, `approval_status` (`active` | `draft` | `archived`), `checksum_sha256`, `created_by` (FK), `created_at`.
5. **`document_chunks`**: `id`, `organization_id` (FK), `document_id` (FK), `chunk_index`, `section_heading`, `page_number`, `content`, `token_count`, `embedding` (`VECTOR(768)` for `nomic-embed-text`), `metadata_json` (`JSONB`), `created_at`. Indexes: `(organization_id, document_id)` and HNSW/IVFFlat vector index on `embedding`.
6. **`enquiries`**: `id`, `organization_id` (FK), `student_id` (FK), `student_email`, `question`, `idempotency_key` (unique per student `(student_id, idempotency_key)`), `category`, `status` (`submitted` | `processing` | `pending_human_review` | `eligible_for_auto_release` | `approved` | `rejected` | `failed`), `ai_answer`, `confidence_score`, `evidence_status` (`supported` | `missing_evidence` | `conflicting` | `uncertain`), `escalation_reason`, `requires_human_review`, `citations_json` (`JSONB`), `retrieved_chunks_json` (`JSONB`), `created_at`, `updated_at`.
7. **`agent_runs`**: `id`, `enquiry_id` (FK), `organization_id` (FK), `orchestration_status`, `total_latency_ms`, `retry_count`, `error_message`, `started_at`, `completed_at`.
8. **`agent_messages`**: `id`, `agent_run_id` (FK), `step_index`, `agent_name`, `input_payload` (`JSONB`), `output_payload` (`JSONB`), `status` (`success` | `retried` | `timed_out` | `failed`), `attempt_count`, `latency_ms`, `error_detail`, `created_at`.
9. **`review_decisions`**: `id`, `enquiry_id` (FK, unique `enquiry_id` to guarantee single active decision), `organization_id` (FK), `reviewer_id` (FK), `reviewer_name`, `decision` (`approve` | `reject`), `reason`, `idempotency_key`, `decided_at`.
10. **`email_deliveries`**: `id`, `enquiry_id` (FK), `organization_id` (FK), `recipient_email`, `dispatch_status` (`not_configured` | `sent` | `failed`), `imap_verified` (`bool`), `imap_checked_at`, `verification_detail` (`JSONB`), `created_at`.
11. **`audit_events`**: `id`, `organization_id` (FK), `actor_user_id` (FK nullable), `actor_role`, `action`, `resource_type`, `resource_id`, `ip_address`, `metadata_json` (`JSONB`), `created_at` (append-only, no update/delete endpoints).

---

## 7. API Contract (`/api/v1`)

### Authentication & Identity
- `POST /api/v1/auth/register` — Register student account in an organization (returns user profile; staff/admin creation restricted to `admin` or seeded bootstrap).
- `POST /api/v1/auth/login` — Authenticate with email + password + organization slug; returns short-lived JWT access token + refresh token.
- `POST /api/v1/auth/refresh` — Rotate refresh token and issue new access token.
- `POST /api/v1/auth/logout` — Revoke active refresh token.
- `GET /api/v1/auth/me` — Return authenticated user ID, role, email, and `organization_id`.

### Knowledge Base & RAG (Tenant-Scoped)
- `POST /api/v1/documents` (`staff` | `admin`) — Upload/ingest Markdown or PDF policy document; chunks, embeds via Ollama, and stores vectors.
- `GET /api/v1/documents` (`student` | `staff` | `admin`) — List policy documents and chunk counts for the caller's organization.
- `GET /api/v1/documents/{document_id}` — Inspect document metadata and sections.
- `POST /api/v1/documents/search` — Execute metadata-filtered hybrid semantic + keyword retrieval with similarity scores and citations.

### Enquiries & Multi-Agent Execution
- `POST /api/v1/enquiries` (`student` | `staff` | `admin`) — Validate question + optional `Idempotency-Key`, execute the 6-agent pipeline, evaluate approval eligibility, persist enquiry + provenance, and return structured response.
- `GET /api/v1/enquiries` — Students see only their own enquiries; staff/admins see all enquiries in their organization (supports `status`, `category`, `search`, pagination).
- `GET /api/v1/enquiries/{enquiry_id}` — Fetch full enquiry detail, citations, retrieved evidence, agent execution summary, and review decision (enforcing ownership/tenant checks).

### Human Approval Workflow & Email Verification (`staff` | `admin`)
- `GET /api/v1/reviews/queue` — List enquiries awaiting human review and summary counts (`pending`, `approved`, `rejected`, `total`).
- `POST /api/v1/reviews/{enquiry_id}/decision` — Submit `approve` or `reject` with required reason and duplicate-submission protection (`409 Conflict` if already decided or matching idempotency key). Triggers SMTP email only on explicit approval when configured.
- `POST /api/v1/reviews/{enquiry_id}/verify-email` — Query configured IMAP inbox for delivery proof and persist `email_deliveries` state.

### Audit & System Health
- `GET /api/v1/audit` (`admin` | `staff`) — Paginated immutable audit trail scoped to `organization_id`.
- `GET /health` — Liveness probe (`status: ok`).
- `GET /ready` — Readiness probe verifying PostgreSQL connectivity and optional Ollama reachability.

---

## 8. Independent Multi-Agent Orchestration Design

A deterministic, typed Python orchestration engine (`backend/agents/orchestrator.py`) coordinates six specialized agents with Pydantic-validated input/output contracts (`AgentMessageEnvelope`), bounded per-agent timeouts, exponential backoff retries on transient Ollama errors, and full step provenance logging:

1. **Enquiry Classifier (`EnquiryClassifierAgent`)**
   - *Responsibility:* Classifies policy domain (`attendance`, `examinations`, `fees`, `library`, `general`), extracts intent/entities, and rejects prompt-injection or malformed inputs.
   - *Structured Output:* `ClassificationResult(domain, intent, key_terms, risk_level, confidence)`.
2. **Policy Retrieval Specialist (`PolicyRetrievalSpecialist`)**
   - *Responsibility:* Executes metadata-filtered vector + lexical retrieval against `document_chunks` scoped to `organization_id`, returning ranked chunks with `document_id`, `source_filename`, `section_heading`, `page_number`, `approval_status`, and `relevance_score`.
   - *Structured Output:* `RetrievalResult(chunks, max_score, missing_evidence_flag)`.
3. **Evidence Verification Specialist (`EvidenceVerificationSpecialist`)**
   - *Responsibility:* Verifies each candidate policy claim strictly against retrieved chunk text, separating `supported_facts` from `unsupported_gaps` and flagging `missing_evidence` when thresholds/evidence are absent.
   - *Structured Output:* `EvidenceVerificationResult(supported_facts, missing_evidence, verification_notes, grounded_score)`.
4. **Conflict Detection Specialist (`ConflictDetectionSpecialist`)**
   - *Responsibility:* Compares active vs. draft/competing chunks (e.g., differing numeric rules, dates, or superseded circulars) using deterministic rule checks + structured LLM verification to surface explicit policy conflicts without silently picking one rule.
   - *Structured Output:* `ConflictAnalysisResult(conflict_detected, conflicts, requires_staff_resolution)`.
5. **Response Generation Specialist (`ResponseGenerationSpecialist`)**
   - *Responsibility:* Drafts a clear, student-facing answer strictly constrained to verified `supported_facts`, attaching exact `[source — section/page]` citations and explicitly stating gaps or conflicts when present. Never invents rules.
   - *Structured Output:* `DraftResponseResult(answer, citations, uncertain, confidence)`.
6. **Human Review Coordinator (`HumanReviewCoordinator`)**
   - *Responsibility:* Evaluates deterministic policy gates (`conflict_detected`, `missing_evidence`, `uncertain`, `confidence < threshold`, `approval_status == "draft"`, or any prior agent error/timeout), sets `requires_human_review`, builds an explicit `escalation_reason`, and marks the response as a draft pending staff authorization.
   - *Structured Output:* `ReviewGateResult(status, requires_human_review, escalation_reason, auto_release_eligible)`.

---

## 9. Security Requirements

- **Password Hashing:** Argon2id (`pwdlib` / `argon2-cffi`) with per-user random salt; plaintext passwords never logged or persisted.
- **Token & Session Handling:** HS256/EdDSA JWT access tokens (short TTL, e.g., 15–30 min) + cryptographically random opaque refresh tokens stored only as SHA-256 hashes with rotation and revocation on logout.
- **Secret Management:** `JWT_SECRET_KEY` and DB credentials loaded strictly from environment variables via `pydantic-settings`; startup fails fast if `JWT_SECRET_KEY` is missing or weak (`< 32` chars) outside explicit test overrides. Never ship hardcoded fallback secrets.
- **RBAC & Tenant Isolation:** FastAPI dependency guards enforce `role in allowed_roles` and inject `current_user.organization_id` into every SQLAlchemy `WHERE` clause (`403 Forbidden` / `404 Not Found` on cross-tenant access).
- **HTTP Hardening:** Strict `CORS_ALLOW_ORIGINS` allowlist (no wildcard `*` with credentials), per-IP / per-user rate limiting (login, register, enquiry submission), security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Content-Security-Policy`), and strict Pydantic payload bounds (`max_length` on inputs).
- **Database Safety:** 100% parameterized SQLAlchemy 2.0 queries; zero string-formatted SQL.

---

## 10. Testing Strategy

- **Unit & Security Tests (`pytest`):** Password hashing, JWT expiry/tampering, RBAC denial (`403`), cross-tenant isolation (`organization_A` cannot read/review `organization_B` enquiries or documents), input validation (`422`), rate-limit enforcement (`429`).
- **RAG Evaluation Suite:** Synthetic multi-policy fixtures (attendance active vs. draft conflict, library borrowing, fee receipts, exam rules, out-of-scope queries) measuring actual retrieval precision@k, recall@k, citation accuracy, and answer faithfulness against ground-truth expectations.
- **Agent & Workflow Tests:** Mocked/fault-injected Ollama failures, timeouts, malformed LLM outputs, retry behavior, conflict detection accuracy, duplicate-submission idempotency (`409 Conflict`), and immutable audit log entries.
- **Integration & Frontend Tests:** End-to-end FastAPI + PostgreSQL integration tests and Streamlit `AppTest` integration against the v1 API client, recording actual measured API latency and agent execution latency without fabricating benchmarks.

---

## 11. Technical Risks & Observed Environment Findings

1. **Docker Daemon & PostgreSQL Availability (Observed in Phase 0):**
   - `psql` is not on system `PATH`, no local PostgreSQL Windows service is installed, and `docker ps` failed because the Docker Desktop Linux engine pipe (`//./pipe/dockerDesktopLinuxEngine`) is currently stopped.
   - *Mitigation:* Docker Desktop (`29.9.3`) is installed. Phase 1/8 will provide `docker-compose.yml` with `pgvector/pgvector:pg16`, and Phase 1 tests will verify against a live PostgreSQL+pgvector container once Docker Desktop is started (plus clean test fixture isolation).
2. **Local Ollama Latency & Structured Output Reliability:**
   - Local `ollama 0.40.21` has `llama3.1:8b` (`4.9 GB`) and `nomic-embed-text:latest` (`274 MB`) available. Running sequential LLM calls on CPU/local GPU can take 10–60s and occasionally return malformed JSON.
   - *Mitigation:* Use Ollama structured JSON output mode (`format="json"`), strict Pydantic schema validation with targeted retry (max 2 attempts), per-agent timeouts, and safe fallback escalation to `pending_human_review`.
3. **Python Version Compatibility:**
   - Both Python `3.13.3` (default PATH) and Python `3.11.9` (`py -3.11`) are installed. We will build the dedicated backend virtual environment using **Python 3.11.9** (`py -3.11 -m venv .venv`) to guarantee smooth wheel compatibility across SQLAlchemy, psycopg, pgvector, and FastAPI dependencies.
4. **Windows Path & Line-Ending Consistency:**
   - Add `.gitattributes` or consistent UTF-8 / LF handling only if needed without altering frontend behavior.
