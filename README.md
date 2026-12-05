# CampusHelpAI — Full-Stack Multi-Agent University Helpdesk

An independently implemented, production-oriented AI university helpdesk platform built with **FastAPI**, **PostgreSQL + pgvector**, **SQLAlchemy 2.0**, **Alembic**, **Ollama** (`nomic-embed-text` + `llama3.1:8b`), a **6-agent orchestration pipeline**, and a **Notion-inspired dark Streamlit workspace**.

Maintained at [`TANTHETA7/CampusHelpAI`](https://github.com/TANTHETA7/CampusHelpAI) by **Tanmay** (`kumartanmay344@gmail.com`).

---

## Key Capabilities

- **Authentication, RBAC & Multi-Tenant Isolation**:
  - Argon2id password hashing (`argon2-cffi`), short-lived HS256 JWT access tokens (`pyjwt`), SHA-256 hashed refresh token rotation, and role-based access control (`student`, `staff`, `admin`).
  - Strict `organization_id` tenant isolation across users, documents, chunks, enquiries, review queues, and audit logs. Students can only view and submit their own enquiries.
- **Independent Hybrid RAG Pipeline (`backend/rag/`)**:
  - Parses and cleans Markdown and PDF (`pypdf`) policy documents into heading- and page-aware overlapping chunks.
  - Generates `768`-dimensional embeddings via Ollama (`/api/embeddings`, `nomic-embed-text:latest`) and stores vectors in PostgreSQL (`pgvector`).
  - Combines cosine vector similarity with normalized lexical keyword overlap, metadata filtering (`policy_domain`, `approval_status`), source citations, missing-evidence detection, and active-vs-draft/threshold conflict detection.
- **6-Agent Typed Orchestration (`backend/agents/`)**:
  - `EnquiryClassifierAgent` → `PolicyRetrievalSpecialist` → `EvidenceVerificationSpecialist` → `ConflictDetectionSpecialist` → `ResponseGenerationSpecialist` → `HumanReviewCoordinator`.
  - Structured Pydantic v2 envelopes, bounded timeouts, retries, deterministic fallback behavior, and full step-level latency/provenance persistence (`agent_runs`, `agent_messages`).
- **Human-in-the-Loop Approval & Auditability (`backend/services/review_service.py`)**:
  - AI responses are always labeled as drafts (`official_decision: false`) until explicitly approved by `staff` or `admin`.
  - Mandatory escalation for policy conflicts, missing evidence, uncertain outputs, draft policy sources, prompt-injection flags, or fallback execution.
  - Duplicate-submission protection (`idempotency_key` + unique decision constraints), immutable `audit_events`, and configurable SMTP dispatch + IMAP inbox verification.
- **Notion-Inspired Dark Frontend (`streamlit_app.py`, `frontend/`)**:
  - Authenticated login/registration, **Student Enquiries**, **My Enquiries**, **Staff Review Desk**, and **Knowledge & Evidence**.

---

## Documentation Index

- [Architecture Overview](docs/ARCHITECTURE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [Security Architecture](docs/SECURITY.md)
- [Local Development Guide](docs/DEVELOPMENT.md)
- [Deployment & Operations](docs/DEPLOYMENT.md)
- [Testing & Evaluation](docs/TESTING.md)
- [Implementation Plan (Phase 0)](docs/INDEPENDENT_IMPLEMENTATION_PLAN.md)

---

## Quick Start (Local Development)

```bash
git clone https://github.com/TANTHETA7/CampusHelpAI.git
cd CampusHelpAI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
# Set DATABASE_URL and a strong >= 32 character JWT_SECRET_KEY in .env
alembic upgrade head
python -m backend.cli --org-slug demo-university --org-name "Demo University" --admin-email admin@demo.edu --admin-password AdminPass123
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
streamlit run streamlit_app.py
```

---

## Third-Party Dependencies & Licenses

| Package | License | Role |
|---|---|---|
| `fastapi`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `alembic`, `pgvector`, `pyjwt`, `argon2-cffi`, `pytest`, `ruff` | `MIT` | Web framework, validation, ORM/migrations, vector type, security, testing |
| `uvicorn`, `httpx`, `pypdf`, `python-dotenv` | `BSD-3-Clause` | ASGI server, HTTP client, PDF extraction, env loading |
| `streamlit`, `requests`, `python-multipart`, `pytest-asyncio`, `pip-audit` | `Apache-2.0` | Frontend UI, HTTP client, multipart uploads, async test runner, CVE audit |
| `psycopg[binary]` | `LGPL-3.0-or-later` | PostgreSQL Python driver |
| `email-validator` | `Unlicense` | Email validation for Pydantic `EmailStr` |
