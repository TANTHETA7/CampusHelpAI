"""Student Enquiries workspace view."""

from __future__ import annotations

import re
import uuid

import streamlit as st

from frontend.api_client import submit_enquiry
from frontend.components import (
    render_empty_state,
    render_enquiry_result,
    render_page_header,
)

EXAMPLE_QUESTIONS = [
    (
        "Attendance threshold",
        "What is the minimum attendance required to appear for the semester examination?",
    ),
    (
        "Library borrowing",
        "How many books can a student borrow from the library and what is the loan period?",
    ),
    (
        "Failed fee transaction",
        "What should I do if my fee amount was debited but the student portal still shows unpaid?",
    ),
    (
        "Hall ticket & revaluation",
        "How do students access hall tickets or apply for examination revaluation?",
    ),
]

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _apply_example(question_text: str) -> None:
    st.session_state["student_question_input"] = question_text
    st.session_state["student_submit_idem_key"] = str(uuid.uuid4())


def _clear_result() -> None:
    st.session_state.pop("last_enquiry", None)


def render_student_view() -> None:
    """Render the authenticated Student Enquiries workspace."""
    user = st.session_state.get("auth_user") or {}

    render_page_header(
        kicker="Student Workspace",
        title="Ask the Campus Helpdesk",
        description=(
            "Submit questions on attendance, examinations, fees, or library policies. "
            "Your enquiry is processed by six specialized agents using organization policy vectors and queued for staff review when required."
        ),
    )

    if "student_question_input" not in st.session_state:
        st.session_state["student_question_input"] = ""
    if "student_email_input" not in st.session_state:
        st.session_state["student_email_input"] = user.get("email", "student@example.edu")
    if "student_submit_idem_key" not in st.session_state:
        st.session_state["student_submit_idem_key"] = str(uuid.uuid4())

    st.markdown(
        '<div class="ch-section-title" style="margin-top:0;">Suggested policy topics</div>'
        '<div class="ch-section-sub">Select a sample question to populate the enquiry form, or write your own below.</div>',
        unsafe_allow_html=True,
    )

    chip_cols = st.columns(len(EXAMPLE_QUESTIONS))
    for idx, (label, prompt_text) in enumerate(EXAMPLE_QUESTIONS):
        with chip_cols[idx]:
            st.button(
                label,
                key=f"example_chip_{idx}",
                use_container_width=True,
                on_click=_apply_example,
                args=(prompt_text,),
                help=prompt_text,
            )

    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    with st.form("student_enquiry_form", clear_on_submit=False):
        question = st.text_area(
            "Your question",
            key="student_question_input",
            placeholder="Example: What is the minimum attendance required to appear for the semester examination?",
            height=120,
        )
        col_email, _ = st.columns([2, 1])
        with col_email:
            student_email = st.text_input(
                "Delivery email",
                key="student_email_input",
                placeholder="student@university.edu",
            )
        submit_col, hint_col = st.columns([1, 3])
        with submit_col:
            submitted = st.form_submit_button(
                "Submit enquiry",
                type="primary",
                use_container_width=True,
            )
        with hint_col:
            st.markdown(
                '<div style="font-size:0.78rem;color:#777777;padding-top:0.5rem;">'
                "Responses are drafts generated from verified policy chunks and are never official decisions until approved by staff."
                "</div>",
                unsafe_allow_html=True,
            )

    if submitted:
        cleaned_q = (question or "").strip()
        cleaned_email = (student_email or "").strip()
        if len(cleaned_q) < 5:
            st.warning("Please enter a complete question (at least 5 characters).")
        elif not _EMAIL_RE.match(cleaned_email):
            st.warning("Please enter a valid email address.")
        else:
            with st.spinner("Running RAG retrieval and multi-agent verification..."):
                data, err = submit_enquiry(
                    question=cleaned_q,
                    student_email=cleaned_email,
                    idempotency_key=st.session_state.get("student_submit_idem_key"),
                )
            if err:
                st.error(f"Could not process enquiry: {err}")
            elif data:
                st.session_state["last_enquiry"] = data
                st.session_state["student_submit_idem_key"] = str(uuid.uuid4())
                st.success(f"Enquiry processed (ID: {data.get('id', 'unknown')}).")

    rec = st.session_state.get("last_enquiry")
    if rec:
        st.divider()
        header_col, action_col = st.columns([4, 1])
        with header_col:
            st.markdown(
                '<div class="ch-section-title" style="margin-top:0;">Enquiry Result</div>',
                unsafe_allow_html=True,
            )
        with action_col:
            st.button(
                "Clear view",
                key="clear_last_enquiry_btn",
                on_click=_clear_result,
                use_container_width=True,
            )
        render_enquiry_result(rec, show_question=True, key_prefix="student_last")
    else:
        render_empty_state(
            "No enquiry submitted in this session",
            "Ask a question above or choose one of the suggested policy topics to view the AI draft, citations, retrieved chunks, and agent verification trace.",
        )
