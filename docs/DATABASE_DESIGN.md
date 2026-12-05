# Database Design (PostgreSQL 16 + `pgvector`)

Schema migrations are managed by Alembic (`alembic/versions/20261205_0001_initial_schema.py`), enabling the `vector` extension (`CREATE EXTENSION IF NOT EXISTS vector`).

## Core Tables

1. **`organizations`**: Tenant boundary (`id` UUID PK, `slug` unique, `name`, `is_active`, `created_at`).
2. **`users`**: Tenant-scoped accounts (`organization_id` FK, unique `(organization_id, email)`, `password_hash`, `role` check in `student|staff|admin`, `is_active`).
3. **`refresh_tokens`**: SHA-256 `token_hash` (unique), `user_id` FK, `expires_at`, `revoked_at`.
4. **`policy_documents`**: Tenant-scoped circulars (`organization_id` FK, unique `(organization_id, checksum_sha256)`, `doc_type` `markdown|pdf`, `policy_domain`, `effective_date`, `approval_status` `active|draft|archived`).
5. **`document_chunks`**: Indexed passages (`document_id` FK, `organization_id` FK, unique `(document_id, chunk_index)`, `section_heading`, `page_number`, `content`, `token_count`, `embedding` `VECTOR(768)`, `metadata_json` `JSONB`).
6. **`enquiries`**: Student questions & AI drafts (`organization_id` FK, `student_id` FK, unique `(student_id, idempotency_key)`, `status`, `ai_answer`, `confidence_score`, `evidence_status`, `conflict_detected`, `missing_evidence`, `requires_human_review`, `escalation_reason`, `citations_json`, `retrieved_chunks_json`, `specialist_summary_json`).
7. **`agent_runs`** & **`agent_messages`**: Orchestration run latency, retry count, and per-step input/output JSONB envelopes and latencies.
8. **`review_decisions`**: Unique `enquiry_id` FK guaranteeing at most one finalized decision per enquiry, `reviewer_id` FK, `reviewer_name`, `decision` `approve|reject`, `reason`, `decided_at`.
9. **`email_deliveries`**: Records SMTP `dispatch_status` (`not_configured|sent|failed`) and IMAP receipt check state (`imap_verified`, `imap_checked_at`, `verification_detail`).
10. **`audit_events`**: Append-only audit log (`organization_id`, `actor_user_id`, `actor_role`, `action`, `resource_type`, `resource_id`, `ip_address`, `metadata_json`, `created_at`).
