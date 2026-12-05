"""Notion-inspired dark theme CSS and design tokens for CampusHelpAI."""

from __future__ import annotations

import streamlit as st

PALETTE = {
    "bg_main": "#191919",
    "bg_sidebar": "#202020",
    "bg_card": "#252525",
    "bg_elevated": "#2B2B2B",
    "bg_hover": "#2F2F2F",
    "border": "#373737",
    "border_subtle": "#2C2C2C",
    "text_primary": "#E6E6E6",
    "text_secondary": "#A0A0A0",
    "text_muted": "#777777",
    "accent_blue": "#5B82B8",
    "accent_blue_hover": "#6D93C7",
    "success": "#4C9A70",
    "warning": "#C69249",
    "error": "#C25E5E",
}


NOTION_DARK_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
    --ch-bg-main: #191919;
    --ch-bg-sidebar: #202020;
    --ch-bg-card: #252525;
    --ch-bg-elevated: #2B2B2B;
    --ch-bg-hover: #2F2F2F;
    --ch-border: #373737;
    --ch-border-subtle: #2C2C2C;
    --ch-text-primary: #E6E6E6;
    --ch-text-secondary: #A0A0A0;
    --ch-text-muted: #777777;
    --ch-accent: #5B82B8;
    --ch-accent-hover: #6D93C7;
    --ch-success: #4C9A70;
    --ch-warning: #C69249;
    --ch-error: #C25E5E;
    --ch-radius: 6px;
    --ch-radius-lg: 8px;
}

/* Base typography and workspace surfaces */
html, body, [class*="css"], .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    color: var(--ch-text-primary);
    background-color: var(--ch-bg-main);
}

[data-testid="stAppViewContainer"] {
    background-color: var(--ch-bg-main);
    color: var(--ch-text-primary);
}

[data-testid="stHeader"] {
    background-color: rgba(25, 25, 25, 0.85) !important;
    backdrop-filter: blur(6px);
    border-bottom: 1px solid transparent;
}

#MainMenu, footer, [data-testid="stDeployButton"] {
    visibility: hidden;
    display: none;
}

.block-container {
    max-width: 1020px;
    padding-top: 2rem;
    padding-bottom: 4rem;
    padding-left: 2.5rem;
    padding-right: 2.5rem;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: var(--ch-bg-sidebar) !important;
    border-right: 1px solid var(--ch-border-subtle);
}

[data-testid="stSidebar"] > div:first-child {
    padding-top: 1.25rem;
    padding-left: 0.9rem;
    padding-right: 0.9rem;
}

.ch-brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.35rem 0.45rem 0.85rem 0.45rem;
    margin-bottom: 0.75rem;
    border-bottom: 1px solid var(--ch-border-subtle);
}

.ch-brand-icon {
    width: 32px;
    height: 32px;
    border-radius: 6px;
    background-color: var(--ch-bg-elevated);
    border: 1px solid var(--ch-border);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    color: var(--ch-text-primary);
}

.ch-brand-title {
    font-size: 0.95rem;
    font-weight: 600;
    color: var(--ch-text-primary);
    letter-spacing: -0.01em;
    line-height: 1.2;
}

.ch-brand-sub {
    font-size: 0.75rem;
    color: var(--ch-text-muted);
    line-height: 1.3;
    margin-top: 2px;
}

.ch-sidebar-label {
    font-size: 0.68rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ch-text-muted);
    padding: 0.5rem 0.5rem 0.35rem 0.5rem;
}

/* Sidebar buttons (navigation) */
[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    justify-content: flex-start !important;
    text-align: left !important;
    border-radius: 6px !important;
    padding: 0.46rem 0.68rem !important;
    font-size: 0.86rem !important;
    font-weight: 500 !important;
    min-height: 36px !important;
    transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease;
    box-shadow: none !important;
}

[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
    background-color: transparent !important;
    border: 1px solid transparent !important;
    color: var(--ch-text-secondary) !important;
}

[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
    background-color: var(--ch-bg-card) !important;
    color: var(--ch-text-primary) !important;
}

[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background-color: var(--ch-bg-elevated) !important;
    border: 1px solid var(--ch-border) !important;
    color: var(--ch-text-primary) !important;
    font-weight: 600 !important;
}

/* Sidebar status panel */
.ch-sys-card {
    background-color: var(--ch-bg-card);
    border: 1px solid var(--ch-border-subtle);
    border-radius: var(--ch-radius-lg);
    padding: 0.75rem 0.8rem;
    margin-top: 0.35rem;
}

.ch-sys-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.3rem 0;
    font-size: 0.8rem;
}

.ch-sys-row + .ch-sys-row {
    border-top: 1px solid var(--ch-border-subtle);
}

.ch-sys-name {
    color: var(--ch-text-secondary);
    font-weight: 500;
}

.ch-status-dot-wrap {
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    font-size: 0.76rem;
    font-weight: 500;
}

.ch-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
    flex-shrink: 0;
}

.ch-dot-ok { background-color: var(--ch-success); }
.ch-dot-err { background-color: var(--ch-error); }
.ch-dot-warn { background-color: var(--ch-warning); }

.ch-sys-meta {
    margin-top: 0.55rem;
    padding-top: 0.5rem;
    border-top: 1px solid var(--ch-border-subtle);
    font-size: 0.73rem;
    color: var(--ch-text-muted);
    line-height: 1.45;
    word-break: break-word;
}

/* Page header */
.ch-page-header {
    padding-bottom: 1.1rem;
    margin-bottom: 1.35rem;
    border-bottom: 1px solid var(--ch-border-subtle);
}

.ch-page-kicker {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ch-text-muted);
    margin-bottom: 0.35rem;
}

.ch-page-title {
    font-size: 1.65rem;
    font-weight: 600;
    color: var(--ch-text-primary);
    letter-spacing: -0.025em;
    line-height: 1.25;
    margin: 0;
}

.ch-page-desc {
    font-size: 0.9rem;
    color: var(--ch-text-secondary);
    line-height: 1.5;
    margin-top: 0.4rem;
    max-width: 740px;
}

/* Section headings */
.ch-section-title {
    font-size: 0.95rem;
    font-weight: 600;
    color: var(--ch-text-primary);
    letter-spacing: -0.01em;
    margin-top: 1.25rem;
    margin-bottom: 0.6rem;
}

.ch-section-sub {
    font-size: 0.82rem;
    color: var(--ch-text-secondary);
    margin-bottom: 0.75rem;
}

/* Main area buttons */
.stApp .block-container .stButton > button,
.stApp .block-container [data-testid="stFormSubmitButton"] > button {
    border-radius: 6px !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    padding: 0.45rem 0.95rem !important;
    min-height: 36px !important;
    transition: background-color 0.14s ease, border-color 0.14s ease;
    box-shadow: none !important;
}

.stApp .block-container .stButton > button[kind="primary"],
.stApp .block-container [data-testid="stFormSubmitButton"] > button[kind="primary"] {
    background-color: var(--ch-accent) !important;
    border: 1px solid #678EC3 !important;
    color: #FFFFFF !important;
}

.stApp .block-container .stButton > button[kind="primary"]:hover,
.stApp .block-container [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
    background-color: var(--ch-accent-hover) !important;
    border-color: #7AA0D3 !important;
}

.stApp .block-container .stButton > button[kind="secondary"],
.stApp .block-container [data-testid="stFormSubmitButton"] > button[kind="secondary"] {
    background-color: var(--ch-bg-card) !important;
    border: 1px solid var(--ch-border) !important;
    color: var(--ch-text-primary) !important;
}

.stApp .block-container .stButton > button[kind="secondary"]:hover,
.stApp .block-container [data-testid="stFormSubmitButton"] > button[kind="secondary"]:hover {
    background-color: var(--ch-bg-elevated) !important;
    border-color: #4A4A4A !important;
}

/* Form & inputs */
[data-testid="stForm"] {
    background-color: var(--ch-bg-card);
    border: 1px solid var(--ch-border);
    border-radius: var(--ch-radius-lg);
    padding: 1.15rem 1.2rem;
}

.stTextInput input, .stTextArea textarea, .stSelectbox [data-baseweb="select"] > div {
    background-color: #1E1E1E !important;
    border: 1px solid var(--ch-border) !important;
    border-radius: 6px !important;
    color: var(--ch-text-primary) !important;
    font-size: 0.9rem !important;
}

.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: var(--ch-accent) !important;
    box-shadow: 0 0 0 1px rgba(91, 130, 184, 0.35) !important;
}

.stTextInput label, .stTextArea label, .stSelectbox label {
    font-size: 0.8rem !important;
    font-weight: 500 !important;
    color: var(--ch-text-secondary) !important;
}

/* Cards & surfaces */
.ch-card {
    background-color: var(--ch-bg-card);
    border: 1px solid var(--ch-border);
    border-radius: var(--ch-radius-lg);
    padding: 1.1rem 1.25rem;
    margin-bottom: 0.9rem;
}

.ch-card-elevated {
    background-color: var(--ch-bg-elevated);
    border: 1px solid var(--ch-border);
    border-radius: var(--ch-radius-lg);
    padding: 1rem 1.15rem;
    margin-bottom: 0.85rem;
}

.ch-answer-body {
    font-size: 0.96rem;
    line-height: 1.65;
    color: var(--ch-text-primary);
    overflow-wrap: anywhere;
}

/* Metric grid */
.ch-stat-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.75rem;
    margin-bottom: 1rem;
}

.ch-stat-card {
    background-color: var(--ch-bg-card);
    border: 1px solid var(--ch-border);
    border-radius: var(--ch-radius-lg);
    padding: 0.85rem 1rem;
}

.ch-stat-label {
    font-size: 0.74rem;
    font-weight: 500;
    color: var(--ch-text-muted);
    text-transform: uppercase;
    letter-spacing: 0.04em;
}

.ch-stat-value {
    font-size: 1.25rem;
    font-weight: 600;
    color: var(--ch-text-primary);
    margin-top: 0.25rem;
    line-height: 1.2;
}

.ch-stat-sub {
    font-size: 0.75rem;
    color: var(--ch-text-secondary);
    margin-top: 0.22rem;
}

/* Badges & pills */
.ch-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    padding: 0.16rem 0.52rem;
    border-radius: 4px;
    font-size: 0.74rem;
    font-weight: 500;
    line-height: 1.35;
    border: 1px solid transparent;
    white-space: nowrap;
}

.ch-badge-neutral {
    background-color: rgba(160, 160, 160, 0.1);
    border-color: rgba(160, 160, 160, 0.22);
    color: var(--ch-text-secondary);
}

.ch-badge-blue {
    background-color: rgba(91, 130, 184, 0.14);
    border-color: rgba(91, 130, 184, 0.3);
    color: #9BB8DF;
}

.ch-badge-green {
    background-color: rgba(76, 154, 112, 0.14);
    border-color: rgba(76, 154, 112, 0.3);
    color: #84C7A2;
}

.ch-badge-amber {
    background-color: rgba(198, 146, 73, 0.14);
    border-color: rgba(198, 146, 73, 0.3);
    color: #DDB375;
}

.ch-badge-red {
    background-color: rgba(194, 94, 94, 0.14);
    border-color: rgba(194, 94, 94, 0.3);
    color: #DC8D8D;
}

.ch-mono {
    font-family: 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace;
    font-size: 0.78rem;
}

/* Notion-style callout */
.ch-callout {
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
    padding: 0.85rem 1rem;
    border-radius: var(--ch-radius-lg);
    border: 1px solid var(--ch-border);
    background-color: var(--ch-bg-card);
    margin: 0.75rem 0;
    font-size: 0.87rem;
    line-height: 1.5;
}

.ch-callout-warn {
    border-left: 3px solid var(--ch-warning);
    background-color: rgba(198, 146, 73, 0.08);
}

.ch-callout-info {
    border-left: 3px solid var(--ch-accent);
    background-color: rgba(91, 130, 184, 0.08);
}

.ch-callout-success {
    border-left: 3px solid var(--ch-success);
    background-color: rgba(76, 154, 112, 0.08);
}

.ch-callout-error {
    border-left: 3px solid var(--ch-error);
    background-color: rgba(194, 94, 94, 0.08);
}

.ch-callout-title {
    font-weight: 600;
    color: var(--ch-text-primary);
    margin-bottom: 0.18rem;
}

.ch-callout-text {
    color: var(--ch-text-secondary);
    overflow-wrap: anywhere;
}

/* Citations & passages */
.ch-citation-item {
    background-color: var(--ch-bg-card);
    border: 1px solid var(--ch-border);
    border-radius: var(--ch-radius);
    padding: 0.7rem 0.9rem;
    margin-bottom: 0.5rem;
}

.ch-citation-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.4rem;
    font-size: 0.83rem;
    font-weight: 600;
    color: var(--ch-text-primary);
}

.ch-citation-ref {
    font-size: 0.78rem;
    color: var(--ch-text-secondary);
    font-weight: 400;
}

.ch-citation-claim {
    font-size: 0.82rem;
    color: var(--ch-text-secondary);
    margin-top: 0.35rem;
    line-height: 1.5;
}

.ch-passage-card {
    background-color: #202020;
    border: 1px solid var(--ch-border);
    border-radius: var(--ch-radius);
    padding: 0.85rem 1rem;
    margin-bottom: 0.65rem;
}

.ch-passage-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-bottom: 0.45rem;
}

.ch-passage-source {
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--ch-text-primary);
}

.ch-passage-text {
    font-size: 0.85rem;
    line-height: 1.58;
    color: var(--ch-text-secondary);
    overflow-wrap: anywhere;
}

/* Expanders */
[data-testid="stExpander"] {
    background-color: var(--ch-bg-card) !important;
    border: 1px solid var(--ch-border) !important;
    border-radius: var(--ch-radius-lg) !important;
    margin-bottom: 0.6rem;
}

[data-testid="stExpander"] summary {
    color: var(--ch-text-primary) !important;
    font-size: 0.88rem !important;
    font-weight: 500 !important;
}

/* Empty state */
.ch-empty {
    background-color: var(--ch-bg-card);
    border: 1px dashed var(--ch-border);
    border-radius: var(--ch-radius-lg);
    padding: 1.8rem 1.4rem;
    text-align: center;
    margin: 0.75rem 0;
}

.ch-empty-title {
    font-size: 0.94rem;
    font-weight: 600;
    color: var(--ch-text-primary);
    margin-bottom: 0.3rem;
}

.ch-empty-desc {
    font-size: 0.84rem;
    color: var(--ch-text-secondary);
    max-width: 460px;
    margin: 0 auto;
    line-height: 1.5;
}

/* Tables & list rows */
.ch-meta-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem 1rem;
    padding-bottom: 0.75rem;
    margin-bottom: 0.85rem;
    border-bottom: 1px solid var(--ch-border-subtle);
    font-size: 0.8rem;
    color: var(--ch-text-secondary);
}

/* Clean divider */
hr {
    border: none;
    border-top: 1px solid var(--ch-border-subtle) !important;
    margin: 1.25rem 0 !important;
}

/* Scrollbars */
::-webkit-scrollbar {
    width: 7px;
    height: 7px;
}
::-webkit-scrollbar-track {
    background: var(--ch-bg-main);
}
::-webkit-scrollbar-thumb {
    background: #333333;
    border-radius: 4px;
}
::-webkit-scrollbar-thumb:hover {
    background: #444444;
}

/* Responsive adjustments */
@media (max-width: 900px) {
    .ch-stat-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .block-container {
        padding-left: 1.35rem;
        padding-right: 1.35rem;
    }
}

@media (max-width: 600px) {
    .ch-stat-grid {
        grid-template-columns: 1fr;
    }
    .block-container {
        padding-left: 0.9rem;
        padding-right: 0.9rem;
        padding-top: 1.4rem;
    }
    .ch-page-title {
        font-size: 1.35rem;
    }
}
</style>
"""


def inject_styles() -> None:
    """Inject the Notion-inspired dark CSS into the Streamlit page."""
    st.markdown(NOTION_DARK_CSS, unsafe_allow_html=True)
