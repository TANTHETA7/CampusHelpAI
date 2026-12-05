"""Optional SMTP notification dispatch and IMAP inbox receipt verification."""

from __future__ import annotations

import email
import imaplib
import smtplib
from datetime import datetime, timezone
from email.header import decode_header, make_header
from email.message import EmailMessage

from backend.core.config import Settings


class EmailService:
    """Sends approved staff responses via SMTP and verifies delivery via IMAP."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def smtp_configured(self) -> bool:
        return bool(self.settings.SMTP_HOST and self.settings.SMTP_USER and self.settings.SMTP_PASSWORD)

    def imap_configured(self) -> bool:
        return bool(self.settings.IMAP_HOST and self.settings.IMAP_USER and self.settings.IMAP_PASSWORD)

    def send_approved_response(
        self,
        *,
        enquiry_id: str,
        recipient_email: str,
        question: str,
        approved_answer: str,
        reviewer_name: str,
    ) -> tuple[str, dict]:
        """Dispatch an email only after explicit staff approval."""
        if not self.smtp_configured():
            return "not_configured", {"note": "SMTP credentials are not configured; email dispatch skipped."}

        msg = EmailMessage()
        msg["Subject"] = f"CampusHelpAI Response [{enquiry_id[:8]}]"
        msg["From"] = self.settings.EMAIL_FROM or self.settings.SMTP_USER
        msg["To"] = recipient_email
        msg.set_content(
            f"Enquiry Reference: {enquiry_id}\n"
            f"Reviewed By: {reviewer_name}\n\n"
            f"Question:\n{question}\n\n"
            f"Official Response:\n{approved_answer}\n"
        )

        try:
            with smtplib.SMTP(self.settings.SMTP_HOST, self.settings.SMTP_PORT, timeout=20) as smtp:
                smtp.starttls()
                smtp.login(self.settings.SMTP_USER, self.settings.SMTP_PASSWORD)
                smtp.send_message(msg)
            return "sent", {"sent_at": datetime.now(timezone.utc).isoformat()}
        except Exception as exc:
            return "failed", {"error": str(exc)}

    def verify_inbox_receipt(self, *, enquiry_id: str) -> tuple[bool, datetime, dict]:
        """Search configured IMAP INBOX for a message referencing enquiry_id."""
        checked_at = datetime.now(timezone.utc)
        if not self.imap_configured():
            return False, checked_at, {
                "verified": False,
                "reason": "IMAP_HOST, IMAP_USER, and IMAP_PASSWORD must be configured to verify inbox receipt.",
            }

        try:
            mail = imaplib.IMAP4_SSL(self.settings.IMAP_HOST, self.settings.IMAP_PORT)
            mail.login(self.settings.IMAP_USER, self.settings.IMAP_PASSWORD)
            mail.select("INBOX")
            since = datetime.now(timezone.utc).strftime("%d-%b-%Y")
            _, data = mail.search(None, "SINCE", since)
            ids = data[0].split() if data and data[0] else []

            ref_prefix = enquiry_id[:8]
            matched_subject: str | None = None
            found = False

            for msg_id in reversed(ids[-100:]):
                _, msg_data = mail.fetch(msg_id, "(RFC822)")
                if not msg_data or not msg_data[0]:
                    continue
                raw = msg_data[0][1]
                parsed = email.message_from_bytes(raw)
                subject = str(make_header(decode_header(parsed.get("Subject", ""))))
                body_text = ""
                if parsed.is_multipart():
                    for part in parsed.walk():
                        if part.get_content_type() == "text/plain":
                            body_text += (part.get_payload(decode=True) or b"").decode(errors="ignore")
                else:
                    body_text = (parsed.get_payload(decode=True) or b"").decode(errors="ignore")

                if ref_prefix in subject or (body_text and enquiry_id in body_text):
                    found = True
                    matched_subject = subject
                    break

            mail.logout()
            return found, checked_at, {
                "verified": found,
                "subject": matched_subject,
                "method": "IMAP inbox search",
            }
        except Exception as exc:
            return False, checked_at, {"verified": False, "reason": str(exc)}
