# Testing & Evaluation Guide

## Running the Test Suite

Ensure PostgreSQL + `pgvector` is running and migrated (`alembic upgrade head`), then run:

```bash
pytest tests -v
```

## Test Coverage Areas

- **Configuration & Security (`tests/test_security_and_config.py`)**: Rejects weak/missing secrets, non-PostgreSQL URLs, wildcard CORS; validates Argon2id hashing, JWT signing/tampering, and refresh token SHA-256 digests.
- **RAG Unit & Metrics (`tests/test_rag_unit.py`)**: Text cleaning, Markdown & PDF parsing, overlapping chunking, active-vs-draft & numeric threshold conflict signals, lexical scoring, and precision/recall/citation accuracy metrics.
- **Multi-Agent Orchestration (`tests/test_agents_unit.py`)**: Domain classification, prompt-injection detection, 6-agent pipeline execution, transient LLM retry + fallback, and missing/conflicting evidence escalation.
- **PostgreSQL + API Integration (`tests/test_db_api_integration.py`)**: End-to-end auth, refresh rotation, RBAC (`403`), cross-student & cross-tenant isolation (`404`), Markdown/PDF ingestion into `pgvector`, hybrid vector search, enquiry idempotency, staff approve/reject + `409` duplicate decision guard, and audit log verification.
- **RAG Evaluation, Latency & Frontend Integration (`tests/test_rag_eval_and_e2e.py`, `tests/test_frontend_integration.py`)**: Added in Batch 3 to measure real retrieval precision/recall, citation accuracy, faithfulness, API/agent latency, and Streamlit `AppTest` workflows against the FastAPI v1 API.
