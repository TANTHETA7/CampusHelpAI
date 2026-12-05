"""Original synthetic university policy texts and minimal PDF generator for testing."""

from __future__ import annotations

ATTENDANCE_ACTIVE_MD = """# Academic Attendance Regulation — REG-ATT-2026-01
Effective date: 01 August 2026

## Minimum Attendance Threshold
All undergraduate students must maintain a minimum of 75% attendance in each enrolled course to sit for end-of-term examinations.

## Medical Condonation
Students with attendance between 65% and 74% due to documented medical emergencies may submit an appeal to the Dean's office within five working days of returning to campus.
"""

ATTENDANCE_DRAFT_CONFLICT_MD = """# Proposed Attendance Revision — DRAFT-ATT-2026-09
Issue date: 18 October 2026

## Proposed Minimum Threshold
A proposed policy memo under review recommends raising the minimum course attendance requirement to 82% starting next academic year. This draft has not been ratified by the Academic Senate.
"""

LIBRARY_ACTIVE_MD = """# Central Library Circulation Policy — REG-LIB-2026-02
Effective date: 10 July 2026

## Borrowing Entitlement
Registered students may borrow up to 4 general circulation books at one time using their campus ID card.

## Loan Duration and Renewals
Standard loans last 14 calendar days and may be renewed once online unless another patron has placed a hold.
"""

FEES_ACTIVE_MD = """# Tuition and Fee Operations — REG-FIN-2026-03
Effective date: 15 June 2026

## Failed Online Payments
If a student's bank account is debited during an online fee payment but the student portal continues to display an unpaid balance, the student must open a Finance Desk ticket attaching the bank transaction reference number and receipt. Refunds or ledger reconciliations are confirmed exclusively by the Finance Office.
"""


def build_minimal_pdf_bytes(text: str) -> bytes:
    """Construct a valid single-page PDF 1.4 byte payload containing ASCII text for pypdf testing."""
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)
