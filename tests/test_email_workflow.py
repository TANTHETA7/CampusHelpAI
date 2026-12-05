"""Tests for SMTP email dispatch and IMAP inbox receipt verification boundary."""

from __future__ import annotations

from email.message import EmailMessage
from unittest.mock import MagicMock, patch

from backend.core.config import Settings
from backend.services.email_service import EmailService


def _settings(**overrides) -> Settings:
    base = {
        "DATABASE_URL": "postgresql+psycopg://campushelp:campushelp@127.0.0.1:5433/campushelp",
        "JWT_SECRET_KEY": "EmailTestSecretKey_Minimum32Chars_2026!",
    }
    base.update(overrides)
    return Settings(**base)


def test_email_service_reports_not_configured_without_credentials() -> None:
    svc = EmailService(_settings())
    status_str, detail = svc.send_approved_response(
        enquiry_id="12345678-1111-1111-1111-111111111111",
        recipient_email="student@demo.edu",
        question="Attendance?",
        approved_answer="75%",
        reviewer_name="Prof. Alpha",
    )
    assert status_str == "not_configured"
    assert "not configured" in detail["note"].lower()

    verified, _, v_detail = svc.verify_inbox_receipt(enquiry_id="12345678-1111-1111-1111-111111111111")
    assert verified is False
    assert "must be configured" in v_detail["reason"]


def test_email_service_sends_and_verifies_when_smtp_and_imap_configured() -> None:
    cfg = _settings(
        SMTP_HOST="smtp.example.org",
        SMTP_USER="sender@example.org",
        SMTP_PASSWORD="app-password",
        IMAP_HOST="imap.example.org",
        IMAP_USER="inbox@example.org",
        IMAP_PASSWORD="app-password",
    )
    svc = EmailService(cfg)

    with patch("backend.services.email_service.smtplib.SMTP") as mock_smtp:
        smtp_inst = mock_smtp.return_value.__enter__.return_value
        status_str, _ = svc.send_approved_response(
            enquiry_id="abcd1234-0000-0000-0000-000000000000",
            recipient_email="student@example.org",
            question="Books?",
            approved_answer="4 books.",
            reviewer_name="Prof. Alpha",
        )
        assert status_str == "sent"
        smtp_inst.starttls.assert_called_once()
        smtp_inst.login.assert_called_once()
        smtp_inst.send_message.assert_called_once()

    msg = EmailMessage()
    msg["Subject"] = "CampusHelpAI Response [abcd1234]"
    msg.set_content("Enquiry Reference: abcd1234-0000-0000-0000-000000000000")

    with patch("backend.services.email_service.imaplib.IMAP4_SSL") as mock_imap:
        imap_inst = mock_imap.return_value
        imap_inst.search.return_value = ("OK", [b"1"])
        imap_inst.fetch.return_value = ("OK", [(b"1 (RFC822)", msg.as_bytes())])
        verified, _, detail = svc.verify_inbox_receipt(enquiry_id="abcd1234-0000-0000-0000-000000000000")
        assert verified is True
        assert detail["subject"] == "CampusHelpAI Response [abcd1234]"
