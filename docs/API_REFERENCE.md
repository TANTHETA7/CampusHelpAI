# API Reference (`/api/v1`)

All endpoints under `/api/v1` (except `/auth/register`, `/auth/login`, `/auth/refresh`) require `Authorization: Bearer <access_token>`.

## Health & Readiness
- `GET /health` → `200 {"status": "ok", "service": "campushelp-api"}`
- `GET /ready` → `200` / `503` reporting `database.ok` and `ollama.ok`.

## Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` (`201`): Registers a `student` user inside `organization_slug` (creates the organization if new). Public registration never assigns `staff` or `admin`.
- `POST /api/v1/auth/users` (`201`, `admin` only): Creates a `student`, `staff`, or `admin` user inside the admin's organization.
- `POST /api/v1/auth/login` (`200`): Validates Argon2id password and returns `access_token`, `refresh_token`, `expires_in`, and `user`.
- `POST /api/v1/auth/refresh` (`200`): Rotates an active refresh token and issues a fresh access/refresh pair.
- `POST /api/v1/auth/logout` (`204`): Revokes the provided refresh token.
- `GET /api/v1/auth/me` (`200`): Returns the authenticated user's profile.

## Knowledge & RAG (`/api/v1/documents`)
- `POST /api/v1/documents` (`201`, `staff` | `admin`): Ingests Markdown policy text, chunks sections, generates Ollama embeddings, and stores vectors.
- `POST /api/v1/documents/upload` (`201`, `staff` | `admin`): Multipart upload for `.md`, `.txt`, or `.pdf` files (`<= 10 MB`).
- `GET /api/v1/documents` (`200`): Lists indexed policy documents and chunk counts for the caller's organization.
- `GET /api/v1/documents/{document_id}` (`200`): Returns metadata for one tenant-scoped document.
- `POST /api/v1/documents/search` (`200`): Runs hybrid pgvector + lexical search with optional `policy_domain`, `approval_status`, and `top_k`.

## Enquiries (`/api/v1/enquiries`)
- `POST /api/v1/enquiries` (`201`): Accepts `{"question", "student_email"?, "idempotency_key"?}`, executes the 6-agent pipeline, persists traces, and returns `EnquiryResponse`.
- `GET /api/v1/enquiries` (`200`): Students receive only their own enquiries; `staff`/`admin` receive all enquiries in their organization. Supports `status`, `category`, `search`, `limit`, `offset`.
- `GET /api/v1/enquiries/{enquiry_id}` (`200`): Returns full enquiry record, citations, chunks, agent steps, decision, and email status (`404` if cross-student or cross-tenant).

## Human Review & Email Verification (`/api/v1/reviews`)
- `GET /api/v1/reviews/queue` (`200`, `staff` | `admin`): Returns queue summary counts and organization enquiries.
- `POST /api/v1/reviews/{enquiry_id}/decision` (`200`, `staff` | `admin`): Accepts `{"decision": "approve" | "reject", "reason", "idempotency_key"?}`. Returns `409 Conflict` if already decided.
- `POST /api/v1/reviews/{enquiry_id}/verify-email` (`200`, `staff` | `admin`): Searches configured IMAP inbox for delivery proof of an approved enquiry.

## Audit Log (`/api/v1/audit`)
- `GET /api/v1/audit` (`200`, `staff` | `admin`): Lists immutable organization audit events (`resource_type`, `limit`, `offset`).
