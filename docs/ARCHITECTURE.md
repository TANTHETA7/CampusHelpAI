# Architecture Overview

CampusHelpAI is structured as a modular, tenant-isolated full-stack application separating presentation (`streamlit_app.py`, `frontend/`), API transport (`backend/api/v1/`), domain services (`backend/services/`), repositories (`backend/repositories/`), persistence (`backend/models/`, `alembic/`), RAG (`backend/rag/`), and multi-agent orchestration (`backend/agents/`).

## Component Diagram

```text
+-------------------------------------------------------------------+
|               Streamlit Workspace (streamlit_app.py)              |
|  Auth Gate | Student Enquiries | My Enquiries | Staff | Knowledge |
+---------------------------------+---------------------------------+
                                  | HTTP + Bearer JWT (/api/v1)
                                  v
+-------------------------------------------------------------------+
|                     FastAPI Tier (backend/main.py)                |
|  SecurityAndAuditMiddleware -> RateLimitMiddleware -> CORSMiddleware
|  Routers: /auth, /documents, /enquiries, /reviews, /audit, /health|
+------+--------------------------+--------------------------+------+
       |                          |                          |
       v                          v                          v
+--------------+      +-----------------------+      +--------------+
| PostgreSQL   |      | HelpdeskOrchestrator  |      | EmailService |
| + pgvector   |      | 6 Typed Agents +      |      | SMTP + IMAP  |
| + Alembic    |      | Retry & Fallback      |      | Verification |
+--------------+      +-----------+-----------+      +--------------+
                                  |
                                  v
                      +-----------------------+
                      | HybridRetriever       |
                      | Ollama Embeddings +   |
                      | Cosine + Lexical      |
                      +-----------------------+
```

## Orchestration Flow

1. **EnquiryClassifierAgent**: Classifies the question into `attendance`, `examinations`, `fees`, `library`, or `general`, extracts key terms, and screens for prompt-injection phrases.
2. **PolicyRetrievalSpecialist**: Queries `HybridRetriever` scoped strictly to the caller's `organization_id` and inferred `policy_domain` (with cross-domain fallback within the same organization if domain-filtered hits are empty).
3. **EvidenceVerificationSpecialist**: Verifies supported claims strictly against retrieved chunk text via Ollama JSON mode (with deterministic fallback on LLM unavailability/malformed JSON) and flags `missing_evidence`.
4. **ConflictDetectionSpecialist**: Evaluates deterministic conflict signals (active-vs-draft circulars, divergent percentage thresholds across sources) plus structured LLM comparison.
5. **ResponseGenerationSpecialist**: Drafts a student-facing answer strictly grounded in `supported_facts` with `[source — reference]` citations. Refuses definitive answers when evidence is missing.
6. **HumanReviewCoordinator**: Applies deterministic authorization gates to set `status` (`pending_human_review` vs `eligible_for_auto_release`), `requires_human_review`, and `escalation_reason`.

All agent step envelopes, latencies, attempt counts, and error details are persisted in `agent_runs` and `agent_messages`.
