"""HTTP client helpers for the CampusHelpAI backend and A2A specialist service."""

from __future__ import annotations

import os
from urllib.parse import urlparse, urlunparse

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_api_base_url() -> str:
    """Return the configured FastAPI backend base URL."""
    return os.getenv("APP_API_URL", "http://localhost:8000").strip().rstrip("/")


def get_a2a_health_url() -> str:
    """Derive the A2A specialist /health URL from A2A_SPECIALIST_URL."""
    raw = os.getenv("A2A_SPECIALIST_URL", "http://localhost:8100/a2a").strip()
    parsed = urlparse(raw)
    path = parsed.path.rstrip("/")
    if path.endswith("/a2a"):
        path = path[:-4]
    health_path = f"{path}/health" if path else "/health"
    return urlunparse((parsed.scheme, parsed.netloc, health_path, "", "", ""))


def _extract_error(exc: Exception) -> str:
    """Extract a readable message from a requests exception."""
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        try:
            payload = exc.response.json()
            if isinstance(payload, dict) and payload.get("detail"):
                return f"HTTP {exc.response.status_code}: {payload['detail']}"
        except ValueError:
            pass
        return f"HTTP {exc.response.status_code}: {exc.response.reason}"
    if isinstance(exc, requests.ConnectionError):
        return "Service unreachable. Confirm the backend process is running."
    if isinstance(exc, requests.Timeout):
        return "Request timed out while waiting for the backend."
    return str(exc)


@st.cache_data(ttl=10, show_spinner=False)
def check_backend_health() -> dict:
    """Check GET /health on the main FastAPI backend."""
    base = get_api_base_url()
    try:
        resp = requests.get(f"{base}/health", timeout=1.5)
        resp.raise_for_status()
        data = resp.json()
        ok = data.get("status") == "ok"
        return {
            "ok": ok,
            "status_text": "Connected" if ok else "Degraded",
            "service": data.get("service", "campushelp-api"),
            "url": base,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "status_text": "Offline",
            "service": "campushelp-api",
            "url": base,
            "error": _extract_error(exc),
        }


@st.cache_data(ttl=10, show_spinner=False)
def check_a2a_health() -> dict:
    """Check GET /health on the separate A2A policy specialist service."""
    url = get_a2a_health_url()
    try:
        resp = requests.get(url, timeout=1.5)
        resp.raise_for_status()
        data = resp.json()
        ok = data.get("status") == "ok"
        return {
            "ok": ok,
            "status_text": "Connected" if ok else "Degraded",
            "service": data.get("service", "a2a-policy-specialist"),
            "url": url,
            "error": None,
        }
    except Exception as exc:
        return {
            "ok": False,
            "status_text": "Offline",
            "service": "a2a-policy-specialist",
            "url": url,
            "error": _extract_error(exc),
        }


def submit_enquiry(question: str, student_email: str) -> tuple[dict | None, str | None]:
    """Submit a student enquiry to POST /api/enquiry."""
    base = get_api_base_url()
    try:
        resp = requests.post(
            f"{base}/api/enquiry",
            json={"question": question, "student_email": student_email},
            timeout=300,
        )
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def list_enquiries() -> tuple[list[dict], str | None]:
    """Fetch all persisted enquiries from GET /api/enquiries."""
    base = get_api_base_url()
    try:
        resp = requests.get(f"{base}/api/enquiries", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return (data if isinstance(data, list) else []), None
    except Exception as exc:
        return [], _extract_error(exc)


def get_enquiry(enquiry_id: str) -> tuple[dict | None, str | None]:
    """Fetch a single enquiry record from GET /api/enquiry/{enquiry_id}."""
    base = get_api_base_url()
    try:
        resp = requests.get(f"{base}/api/enquiry/{enquiry_id.strip()}", timeout=10)
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def submit_decision(
    enquiry_id: str,
    decision: str,
    staff_name: str,
    staff_comment: str = "",
) -> tuple[dict | None, str | None]:
    """Submit a staff approve/reject decision to POST /api/enquiry/{enquiry_id}/decision."""
    base = get_api_base_url()
    try:
        resp = requests.post(
            f"{base}/api/enquiry/{enquiry_id}/decision",
            json={
                "decision": decision,
                "staff_name": staff_name,
                "staff_comment": staff_comment,
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)


def verify_email_receipt(enquiry_id: str) -> tuple[dict | None, str | None]:
    """Verify actual inbox receipt via POST /api/verify-email."""
    base = get_api_base_url()
    try:
        resp = requests.post(
            f"{base}/api/verify-email",
            json={"enquiry_id": enquiry_id.strip()},
            timeout=45,
        )
        resp.raise_for_status()
        return resp.json(), None
    except Exception as exc:
        return None, _extract_error(exc)
