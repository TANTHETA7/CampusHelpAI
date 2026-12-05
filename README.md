# CampusHelpAI — Frontend Workspace

A Notion-inspired dark Streamlit workspace for **CampusHelpAI**, authored and maintained by **Tanmay** ([`TANTHETA7`](https://github.com/TANTHETA7)).

> **Scope Note:** This repository contains **only the frontend UI layer** (`streamlit_app.py`, `.streamlit/config.toml`, and `frontend/`). Backend orchestration services, RAG pipelines, agent definitions, n8n workflows, and policy documents are **not included** and must be provided separately by an independently authorized backend deployment.

---

## 1. Frontend Architecture

```text
CampusHelpAI/
├── .streamlit/
│   └── config.toml                # Streamlit dark theme defaults (#191919 / #202020)
├── frontend/
│   ├── __init__.py
│   ├── api_client.py              # HTTP client & cached health checks (APP_API_URL, A2A_SPECIALIST_URL)
│   ├── components.py              # Reusable badges, callouts, citations, RAG & A2A panels
│   ├── styles.py                  # Notion-inspired dark theme CSS & responsive rules
│   └── views/
│       ├── __init__.py
│       ├── student.py             # Student Enquiries form & result view
│       ├── history.py             # My Enquiries archive & ID lookup
│       ├── staff.py               # Staff Review Desk & IMAP receipt verification UI
│       └── knowledge.py           # Optional local docs/ & citation browser
├── .env.example                   # Frontend environment variable template
├── .gitignore
├── README.md
├── requirements.txt               # Frontend-only dependencies (streamlit, requests, python-dotenv)
└── streamlit_app.py               # Application shell, sidebar navigation & routing
```

---

## 2. UI Views & Backend-Dependent Features

All live data, AI inference, human-in-the-loop persistence, and email verification actions depend on an external backend API configured via `APP_API_URL` and `A2A_SPECIALIST_URL`:

1. **Sidebar System Status** (`streamlit_app.py`, `frontend/api_client.py`)
   - Checks `GET {APP_API_URL}/health` and the A2A specialist `/health` endpoint derived from `A2A_SPECIALIST_URL` (cached for 10 seconds with manual refresh).
   - Displays `Offline` gracefully when no backend is connected.
2. **Student Enquiries** (`frontend/views/student.py`)
   - **Frontend-only:** Suggested policy topic chips, client-side question length & email validation, session-state persistence.
   - **Backend-dependent:** Submitting an enquiry sends `POST {APP_API_URL}/api/enquiry` (`{"question", "student_email"}`) and renders the returned answer, confidence score, escalation reason, citations, retrieved RAG passages, and A2A specialist response.
3. **My Enquiries** (`frontend/views/history.py`)
   - **Backend-dependent:** Lists records from `GET {APP_API_URL}/api/enquiries` with client-side search/email/status filtering, and inspects individual records via `GET {APP_API_URL}/api/enquiry/{enquiry_id}`.
4. **Staff Review Desk & Email Verification** (`frontend/views/staff.py`)
   - **Frontend-only:** Two-step inline confirmation and session-state guards to prevent duplicate approval/rejection requests on Streamlit reruns.
   - **Backend-dependent:** Loads queue counts and records from `GET {APP_API_URL}/api/enquiries`, submits decisions to `POST {APP_API_URL}/api/enquiry/{enquiry_id}/decision` (`{"decision", "staff_name", "staff_comment"}`), and verifies inbox delivery via `POST {APP_API_URL}/api/verify-email` (`{"enquiry_id"}`).
5. **Knowledge & Evidence** (`frontend/views/knowledge.py`)
   - Reads optional local `.md` / `.txt` policy files from a local `docs/` directory if present (none are bundled in this repository) and overlays retrieval/citation counts from `GET {APP_API_URL}/api/enquiries`.

---

## 3. Expected Backend API Contract

To connect this frontend to an independently authorized backend service, implement or expose the following JSON HTTP endpoints:

| Method | Endpoint | Request / Purpose |
|---|---|---|
| `GET` | `/health` | Returns `{"status": "ok", ...}` on both `APP_API_URL` and A2A `/health` |
| `POST` | `/api/enquiry` | `{"question": str, "student_email": str}` → returns enquiry record JSON |
| `GET` | `/api/enquiries` | Returns list of enquiry record objects |
| `GET` | `/api/enquiry/{enquiry_id}` | Returns a single enquiry record object |
| `POST` | `/api/enquiry/{enquiry_id}/decision` | `{"decision": "approve" \| "reject", "staff_name": str, "staff_comment": str}` |
| `POST` | `/api/verify-email` | `{"enquiry_id": str}` → returns `{"verified": bool, ...}` |

---

## 4. Setup & Running Locally

### Prerequisites
- Python 3.10–3.12

### Installation (Windows PowerShell)

```powershell
git clone https://github.com/TANTHETA7/CampusHelpAI.git
cd CampusHelpAI
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

### Installation (macOS / Linux)

```bash
git clone https://github.com/TANTHETA7/CampusHelpAI.git
cd CampusHelpAI
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

### Configure Backend URLs

Edit `.env` to point to your authorized backend and A2A health endpoints:

```env
APP_API_URL=http://localhost:8000
A2A_SPECIALIST_URL=http://localhost:8100/a2a
```

### Start the Frontend

```bash
streamlit run streamlit_app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`).
