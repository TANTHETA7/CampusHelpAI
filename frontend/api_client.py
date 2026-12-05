"""HTTP client helpers for CampusHelpAI FastAPI /api/v1 backend."""

from __future__ import annotations

import os
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_api_base_url() -> str:
    """Return the configured FastAPI backend base URL."""
    return os.getenv("APP_API_URL", "http://localhost:8000").strip().rstrip("/")


def _extract_error(exc: Exception) -> str:
    """Extract a readable message from a requests exception."""
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        try:
            payload = exc.response.json()
            if isinstance(payload, dict) and payload.get("detail"):
                detail = payload["detail"]
                if isinstance(detail, list):
                    msgs = [str(item.get("msg", item)) for item in detail if isinstance(item, dict)]
                    return f"HTTP {exc.response.status_code}: {'; '.join(msgs) or detail}"
                return f"HTTP {exc.response.status_code}: {detail}"
        except ValueError:
            pass
        return f"HTTP {exc.response.status_code}: {exc.response.reason}"
    if isinstance(exc, requests.ConnectionError):
        return "Backend API unreachable. Verify the FastAPI server is running."
    if isinstance(exc, requests.Timeout):
        return "Request timed out while waiting for the backend."
    return str(exc)


@st.cache_data(ttl=10, show_spinner=False)
def check_backend_health() -> dict:
    """Check GET /health on the FastAPI backend."""
    base = get_api_base_url()
    try:
        resp = requests.get(f"{base}/health", timeout=1.5)
        resp.raise_for_status()
        data = resp.json()
        ok = data.get("status") == "ok"
        return {
            "ok": ok,
            "status_text": "Connected" if ok else "Degraded",
            "url": base,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "status_text": "Offline",
            "url": base,
            "error": _extract_error(exc),
        }


@st.cache_data(ttl=10, show_spinner=False)
def check_backend_readiness() -> dict:
    """Check GET /ready for PostgreSQL and Ollama readiness."""
    base = get_api_base_url()
    try:
        resp = requests.get(f"{base}/ready", timeout=2.0)
        data = resp.json() if resp.content else {}
        db_ok = bool((data.get("database") or {}).get("ok", False))
        ollama_ok = bool((data.get("ollama") or {}).get("ok", False))
        return {
            "ok": resp.status_code == 200 and db_ok,
            "db_ok": db_ok,
            "ollama_ok": ollama_ok,
            "error": None if db_ok else (data.get("database") or {}).get("error"),
        }
    except Exception as exc:
        return {
            "ok": False,
            "db_ok": False,
            "ollama_ok": False,
            "error": _extract_error(exc),
        }


def register_student(
    *,
    email: str,
    password: str,
    full_name: str,
    organization_slug: str,
    organization_name: str | None = None,
) -> tuple[dict | None, str | None]:
    base = get_api_base_url()
    payload: dict[str, Any] = {
        "email": email.strip(),
        "password": password,
        "full_name": full_name.strip(),
        "organization_slug": organization_slug.strip().lower(),
    }
    if organization_name and organization_name.strip():
        payload["organization_name"] = organization_name.strip()
    try:
        resp = requests.post(f"{base}/api/v1/auth/register", json=payload, timeout=15)
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def login_user(*, email: str, password: str, organization_slug: str) -> tuple[dict | None, str | None]:
    base = get_api_base_url()
    try:
        resp = requests.post(
            f"{base}/api/v1/auth/login",
            json={
                "email": email.strip(),
                "password": password,
                "organization_slug": organization_slug.strip().lower(),
            },
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def refresh_session(refresh_token: str) -> tuple[dict | None, str | None]:
    base = get_api_base_url()
    try:
        resp = requests.post(
            f"{base}/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def logout_session(*, access_token: str, refresh_token: str) -> None:
    base = get_api_base_url()
    try:
        requests.post(
            f"{base}/api/v1/auth/logout",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"refresh_token": refresh_token},
            timeout=10,
        )
    except Exception:
        pass


def _authorized_request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    timeout: int = 30,
    **kwargs,
) -> tuple[Any | None, str | None]:
    base = get_api_base_url()
    access = token or st.session_state.get("auth_access_token")
    if not access:
        return None, "Authentication required. Please sign in."

    headers = dict(kwargs.pop("headers", {}) or {})
    headers["Authorization"] = f"Bearer {access}"

    try:
        resp = requests.request(method, f"{base}{path}", headers=headers, timeout=timeout, **kwargs)
        if resp.status_code == 401:
            refresh_tok = st.session_state.get("auth_refresh_token")
            if refresh_tok:
                ref_data, ref_err = refresh_session(refresh_tok)
                if ref_data and not ref_err:
                    st.session_state["auth_access_token"] = ref_data["access_token"]
                    st.session_state["auth_refresh_token"] = ref_data["refresh_token"]
                    st.session_state["auth_user"] = ref_data["user"]
                    headers["Authorization"] = f"Bearer {ref_data['access_token']}"
                    resp = requests.request(method, f"{base}{path}", headers=headers, timeout=timeout, **kwargs)
        resp.raise_for_status()
        if resp.status_code == 204 or not resp.content:
            return {}, None
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def submit_enquiry(
    *,
    question: str,
    student_email: str | None = None,
    idempotency_key: str | None = None,
) -> tuple[dict | None, str | None]:
    payload: dict[str, Any] = {"question": question}
    if student_email:
        payload["student_email"] = student_email
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key
    return _authorized_request("POST", "/api/v1/enquiries", json=payload, timeout=180)


def list_enquiries(
    *,
    status_filter: str | None = None,
    search: str | None = None,
) -> tuple[list[dict], str | None]:
    params: dict[str, Any] = {"limit": 200}
    if status_filter:
        params["status"] = status_filter
    if search:
        params["search"] = search
    data, err = _authorized_request("GET", "/api/v1/enquiries", params=params, timeout=15)
    return (data if isinstance(data, list) else []), err


def get_enquiry(enquiry_id: str) -> tuple[dict | None, str | None]:
    return _authorized_request("GET", f"/api/v1/enquiries/{enquiry_id.strip()}", timeout=15)


def get_review_queue() -> tuple[dict | None, str | None]:
    return _authorized_request("GET", "/api/v1/reviews/queue", timeout=15)


def submit_review_decision(
    *,
    enquiry_id: str,
    decision: str,
    reason: str,
    idempotency_key: str | None = None,
) -> tuple[dict | None, str | None]:
    payload: dict[str, Any] = {"decision": decision, "reason": reason}
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key
    return _authorized_request(
        "POST",
        f"/api/v1/reviews/{enquiry_id}/decision",
        json=payload,
        timeout=30,
    )


def verify_email_receipt(enquiry_id: str) -> tuple[dict | None, str | None]:
    return _authorized_request("POST", f"/api/v1/reviews/{enquiry_id.strip()}/verify-email", timeout=45)


def list_documents() -> tuple[list[dict], str | None]:
    data, err = _authorized_request("GET", "/api/v1/documents", timeout=15)
    return (data if isinstance(data, list) else []), err


def search_documents(
    *,
    query: str,
    policy_domain: str | None = None,
    approval_status: str | None = None,
    top_k: int = 5,
) -> tuple[list[dict], str | None]:
    payload: dict[str, Any] = {"query": query, "top_k": top_k}
    if policy_domain:
        payload["policy_domain"] = policy_domain
    if approval_status:
        payload["approval_status"] = approval_status
    data, err = _authorized_request("POST", "/api/v1/documents/search", json=payload, timeout=30)
    return (data if isinstance(data, list) else []), err


def ingest_markdown_document(
    *,
    title: str,
    source_filename: str,
    content: str,
    policy_domain: str = "general",
    effective_date: str | None = None,
    approval_status: str = "active",
) -> tuple[dict | None, str | None]:
    payload: dict[str, Any] = {
        "title": title,
        "source_filename": source_filename,
        "content": content,
        "policy_domain": policy_domain,
        "approval_status": approval_status,
    }
    if effective_date:
        payload["effective_date"] = effective_date
    return _authorized_request("POST", "/api/v1/documents", json=payload, timeout=60)


def upload_policy_file(
    *,
    file_bytes: bytes,
    filename: str,
    title: str,
    policy_domain: str = "general",
    effective_date: str | None = None,
    approval_status: str = "active",
) -> tuple[dict | None, str | None]:
    data = {
        "title": title,
        "policy_domain": policy_domain,
        "approval_status": approval_status,
    }
    if effective_date:
        data["effective_date"] = effective_date
    files = {"file": (filename, file_bytes)}
    return _authorized_request("POST", "/api/v1/documents/upload", data=data, files=files, timeout=60)


def list_audit_events(limit: int = 50) -> tuple[list[dict], str | None]:
    data, err = _authorized_request("GET", "/api/v1/audit", params={"limit": limit}, timeout=15)
    return (data if isinstance(data, list) else []), err
