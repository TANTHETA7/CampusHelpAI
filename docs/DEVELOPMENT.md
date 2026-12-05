# Local Development Guide

## Prerequisites
- Python 3.11+
- Docker Desktop (for PostgreSQL 16 + `pgvector`)
- Ollama (`llama3.1:8b` and `nomic-embed-text:latest`)

## Setup Steps

1. **Create virtual environment & install packages**:
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt -r requirements-dev.txt
   ```
2. **Start PostgreSQL + `pgvector`**:
   ```powershell
   docker compose up -d postgres
   ```
3. **Configure `.env`**:
   Copy `.env.example` to `.env` and set a strong `JWT_SECRET_KEY` (at least 32 random characters) and `DATABASE_URL`.
4. **Run Alembic migrations**:
   ```powershell
   alembic upgrade head
   ```
5. **Bootstrap an organization & admin account**:
   ```powershell
   python -m backend.cli --org-slug demo-university --org-name "Demo University" --admin-email admin@demo.edu --admin-password AdminPass123
   ```
6. **Pull Ollama models (if not already present)**:
   ```bash
   ollama pull nomic-embed-text:latest
   ollama pull llama3.1:8b
   ```
7. **Start Backend & Frontend**:
   ```bash
   uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   streamlit run streamlit_app.py
   ```
