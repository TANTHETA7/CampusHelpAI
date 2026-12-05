# Deployment & Operations Guide

## Architecture Topology (Docker Compose)

- `postgres` (`pgvector/pgvector:pg16`): Internal database service with persistent named volume `campushelp_pgdata` and `pg_isready` healthcheck.
- `api` (`Dockerfile.api`): Runs `alembic upgrade head` on startup (or dedicated migration job) followed by `uvicorn backend.main:app` on port `8000`, bound to localhost or behind a TLS reverse proxy in production.
- `frontend` (`Dockerfile.frontend`): Runs `streamlit run streamlit_app.py` on port `8501`, communicating with `api` over the internal Docker network (`APP_API_URL=http://api:8000`).
- **Ollama**: Runs on the host or an internal private network (`OLLAMA_BASE_URL`); **never bind Ollama publicly (`0.0.0.0:11434` exposed to the internet)**.

## Production Hardening Checklist

1. Set `APP_ENV=production` (disables `/docs` and `/redoc` OpenAPI UI).
2. Generate a unique 64-character `JWT_SECRET_KEY` per environment.
3. Restrict `CORS_ALLOW_ORIGINS` strictly to your HTTPS frontend origin.
4. Terminate TLS (HTTPS) in front of both the API and Streamlit using Nginx/Caddy/ALB.
5. Configure SMTP & IMAP credentials only via secret injection (never baked into images or `.env` committed to Git).

## Backup & Recovery

### Logical Database Backup
```bash
docker exec campushelp-postgres pg_dump -U campushelp -Fc campushelp > campushelp_backup.dump
```

### Restore Procedure
```bash
docker exec -i campushelp-postgres pg_restore -U campushelp -d campushelp --clean --if-exists < campushelp_backup.dump
```

### Migration Rollback
```bash
alembic downgrade -1
```
