"""Authentication workspace view (Sign In & Student Registration)."""

from __future__ import annotations

import streamlit as st

from frontend.api_client import login_user, register_student
from frontend.components import render_page_header


def render_auth_view() -> None:
    """Render Notion-inspired login and student registration forms."""
    render_page_header(
        kicker="Workspace Access",
        title="Sign in to CampusHelpAI",
        description=(
            "Authenticate with your university organization credentials. "
            "Student accounts can submit and track their own enquiries; staff and admin accounts can review queues and manage policy documents."
        ),
    )

    tab_login, tab_register = st.tabs(["Sign in", "Create student account"])

    with tab_login:
        with st.form("login_form"):
            org_slug = st.text_input(
                "Organization slug",
                value=st.session_state.get("auth_last_org", "demo-university"),
                placeholder="e.g. demo-university",
                key="login_org_slug",
            )
            email = st.text_input("Email address", placeholder="student@university.edu", key="login_email")
            password = st.text_input("Password", type="password", key="login_password")
            submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)

        if submitted:
            if not org_slug.strip() or not email.strip() or not password:
                st.warning("Enter organization slug, email, and password.")
            else:
                with st.spinner("Authenticating..."):
                    data, err = login_user(
                        email=email,
                        password=password,
                        organization_slug=org_slug,
                    )
                if err:
                    st.error(err)
                elif data:
                    st.session_state["auth_access_token"] = data["access_token"]
                    st.session_state["auth_refresh_token"] = data["refresh_token"]
                    st.session_state["auth_user"] = data["user"]
                    st.session_state["auth_last_org"] = org_slug.strip().lower()
                    st.session_state["active_page"] = "staff" if data["user"]["role"] in {"staff", "admin"} else "student"
                    st.rerun()

    with tab_register:
        with st.form("register_form"):
            r_org_slug = st.text_input(
                "Organization slug",
                value="demo-university",
                placeholder="lowercase letters, numbers, hyphens",
                key="reg_org_slug",
            )
            r_org_name = st.text_input(
                "Organization name (if creating a new organization)",
                placeholder="Demo University",
                key="reg_org_name",
            )
            r_name = st.text_input("Full name", placeholder="Jane Doe", key="reg_full_name")
            r_email = st.text_input("Email address", placeholder="jane@university.edu", key="reg_email")
            r_pass = st.text_input(
                "Password (minimum 8 characters, with letters and numbers)",
                type="password",
                key="reg_password",
            )
            reg_submitted = st.form_submit_button("Register student account", type="primary", use_container_width=True)

        if reg_submitted:
            if not r_org_slug.strip() or not r_name.strip() or not r_email.strip() or len(r_pass) < 8:
                st.warning("Complete all required fields and use a password of at least 8 characters.")
            else:
                with st.spinner("Creating student account..."):
                    user_data, err = register_student(
                        email=r_email,
                        password=r_pass,
                        full_name=r_name,
                        organization_slug=r_org_slug,
                        organization_name=r_org_name,
                    )
                if err:
                    st.error(err)
                elif user_data:
                    st.success(
                        f"Student account created for {user_data['email']} in {user_data['organization_slug']}. "
                        "Switch to the Sign in tab to authenticate."
                    )
