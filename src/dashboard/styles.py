"""Centralized design system tokens and theme-aware CSS for the Streamlit dashboard.

Supports both Dark Mode (default, exact SaaS palette) and Light Mode via CSS custom
properties injected cleanly into the Streamlit app using stable data-testid hooks.
"""

from __future__ import annotations

import streamlit as st

DARK_TOKENS: dict[str, str] = {
    "bg": "#0D1117",
    "sidebar": "#111827",
    "surface": "#161B22",
    "surface_elevated": "#1C2128",
    "surface_hover": "#21262D",
    "border": "#30363D",
    "border_subtle": "#21262D",
    "accent": "#25D366",
    "accent_hover": "#1EB858",
    "accent_soft": "rgba(37, 211, 102, 0.12)",
    "accent_border": "rgba(37, 211, 102, 0.35)",
    "accent_text": "#052E16",
    "text": "#F0F6FC",
    "text_secondary": "#9CA3AF",
    "text_muted": "#6E7681",
    "success": "#22C55E",
    "success_soft": "rgba(34, 197, 94, 0.12)",
    "success_border": "rgba(34, 197, 94, 0.32)",
    "success_text": "#86EFAC",
    "error": "#EF4444",
    "error_soft": "rgba(239, 68, 68, 0.12)",
    "error_border": "rgba(239, 68, 68, 0.32)",
    "error_text": "#FCA5A5",
    "warning": "#F59E0B",
    "warning_soft": "rgba(245, 158, 11, 0.12)",
    "warning_border": "rgba(245, 158, 11, 0.32)",
    "warning_text": "#FCD34D",
    "info": "#3B82F6",
    "info_soft": "rgba(59, 130, 246, 0.12)",
    "info_border": "rgba(59, 130, 246, 0.32)",
    "info_text": "#93C5FD",
    "wa_canvas": "#0B141A",
    "wa_bubble": "#005C4B",
    "wa_bubble_text": "#E9EDEF",
    "wa_bubble_meta": "rgba(233, 237, 239, 0.68)",
    "wa_header": "#1F2C34",
    "shadow_sm": "0 1px 2px rgba(0, 0, 0, 0.35)",
    "code_bg": "#0B0F14",
}

LIGHT_TOKENS: dict[str, str] = {
    "bg": "#F8FAFC",
    "sidebar": "#FFFFFF",
    "surface": "#FFFFFF",
    "surface_elevated": "#F1F5F9",
    "surface_hover": "#E2E8F0",
    "border": "#D1D9E2",
    "border_subtle": "#E5E7EB",
    "accent": "#16A34A",
    "accent_hover": "#15803D",
    "accent_soft": "rgba(22, 163, 74, 0.10)",
    "accent_border": "rgba(22, 163, 74, 0.30)",
    "accent_text": "#FFFFFF",
    "text": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "success": "#16A34A",
    "success_soft": "rgba(22, 163, 74, 0.10)",
    "success_border": "rgba(22, 163, 74, 0.30)",
    "success_text": "#166534",
    "error": "#DC2626",
    "error_soft": "rgba(220, 38, 38, 0.08)",
    "error_border": "rgba(220, 38, 38, 0.28)",
    "error_text": "#991B1B",
    "warning": "#D97706",
    "warning_soft": "rgba(217, 119, 6, 0.10)",
    "warning_border": "rgba(217, 119, 6, 0.32)",
    "warning_text": "#92400E",
    "info": "#2563EB",
    "info_soft": "rgba(37, 99, 235, 0.09)",
    "info_border": "rgba(37, 99, 235, 0.28)",
    "info_text": "#1E40AF",
    "wa_canvas": "#EFEAE2",
    "wa_bubble": "#D9FDD3",
    "wa_bubble_text": "#111B21",
    "wa_bubble_meta": "#667781",
    "wa_header": "#F0F2F5",
    "shadow_sm": "0 1px 3px rgba(15, 23, 42, 0.06)",
    "code_bg": "#F1F5F9",
}


def get_tokens(theme: str = "dark") -> dict[str, str]:
    return LIGHT_TOKENS if theme == "light" else DARK_TOKENS


def build_css(theme: str = "dark") -> str:
    t = get_tokens(theme)
    color_scheme = "light" if theme == "light" else "dark"

    return f"""
<style>
:root {{
    color-scheme: {color_scheme};
    --wa-bg: {t["bg"]};
    --wa-sidebar: {t["sidebar"]};
    --wa-surface: {t["surface"]};
    --wa-surface-elevated: {t["surface_elevated"]};
    --wa-surface-hover: {t["surface_hover"]};
    --wa-border: {t["border"]};
    --wa-border-subtle: {t["border_subtle"]};
    --wa-accent: {t["accent"]};
    --wa-accent-hover: {t["accent_hover"]};
    --wa-accent-soft: {t["accent_soft"]};
    --wa-accent-border: {t["accent_border"]};
    --wa-accent-text: {t["accent_text"]};
    --wa-text: {t["text"]};
    --wa-text-secondary: {t["text_secondary"]};
    --wa-text-muted: {t["text_muted"]};
    --wa-success: {t["success"]};
    --wa-success-soft: {t["success_soft"]};
    --wa-success-border: {t["success_border"]};
    --wa-success-text: {t["success_text"]};
    --wa-error: {t["error"]};
    --wa-error-soft: {t["error_soft"]};
    --wa-error-border: {t["error_border"]};
    --wa-error-text: {t["error_text"]};
    --wa-warning: {t["warning"]};
    --wa-warning-soft: {t["warning_soft"]};
    --wa-warning-border: {t["warning_border"]};
    --wa-warning-text: {t["warning_text"]};
    --wa-info: {t["info"]};
    --wa-info-soft: {t["info_soft"]};
    --wa-info-border: {t["info_border"]};
    --wa-info-text: {t["info_text"]};
    --wa-canvas: {t["wa_canvas"]};
    --wa-bubble: {t["wa_bubble"]};
    --wa-bubble-text: {t["wa_bubble_text"]};
    --wa-bubble-meta: {t["wa_bubble_meta"]};
    --wa-wa-header: {t["wa_header"]};
    --wa-shadow-sm: {t["shadow_sm"]};
    --wa-code-bg: {t["code_bg"]};
    --wa-radius: 10px;
    --wa-radius-sm: 7px;
}}

/* ============================================================
   Global App Shell & Typography
   ============================================================ */
html, body, .stApp {{
    background-color: var(--wa-bg) !important;
    color: var(--wa-text) !important;
    font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    -webkit-font-smoothing: antialiased;
}}

[data-testid="stAppViewContainer"],
[data-testid="stMain"] {{
    background-color: var(--wa-bg) !important;
    color: var(--wa-text) !important;
}}

[data-testid="stHeader"] {{
    background-color: transparent !important;
    height: 2.5rem;
}}

[data-testid="stMainBlockContainer"],
.block-container {{
    padding-top: 1.4rem !important;
    padding-bottom: 3rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
    max-width: 1320px !important;
}}

@media (max-width: 900px) {{
    [data-testid="stMainBlockContainer"],
    .block-container {{
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }}
}}

/* Ensure headings, labels, markdown text maintain high contrast */
h1, h2, h3, h4, h5, h6,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5,
[data-testid="stMarkdownContainer"] h6 {{
    color: var(--wa-text) !important;
    letter-spacing: -0.02em;
    font-weight: 650;
}}

[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li,
label,
[data-testid="stWidgetLabel"] p {{
    color: var(--wa-text) !important;
}}

[data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p {{
    color: var(--wa-text-secondary) !important;
    font-size: 0.83rem !important;
}}

/* Inline code */
code {{
    background-color: var(--wa-code-bg) !important;
    color: var(--wa-accent) !important;
    border: 1px solid var(--wa-border-subtle);
    border-radius: 5px;
    padding: 0.1rem 0.38rem;
    font-size: 0.84em;
}}

pre, [data-testid="stCodeBlock"] pre {{
    background-color: var(--wa-code-bg) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius-sm) !important;
    color: var(--wa-text) !important;
}}

hr, [data-testid="stDivider"] hr {{
    border-color: var(--wa-border-subtle) !important;
    margin: 1.1rem 0 !important;
}}

/* ============================================================
   Sidebar
   ============================================================ */
[data-testid="stSidebar"] {{
    background-color: var(--wa-sidebar) !important;
    border-right: 1px solid var(--wa-border) !important;
}}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
    color: var(--wa-text) !important;
}}

[data-testid="stSidebarContent"] {{
    padding-top: 1rem !important;
    padding-left: 0.85rem !important;
    padding-right: 0.85rem !important;
}}

/* Sidebar navigation radio -> clean Linear-style nav list */
[data-testid="stSidebar"] [data-testid="stRadio"] > div[role="radiogroup"] {{
    gap: 0.2rem !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label {{
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    padding: 0.5rem 0.72rem !important;
    border-radius: var(--wa-radius-sm) !important;
    border: 1px solid transparent !important;
    cursor: pointer !important;
    transition: background-color 0.12s ease, border-color 0.12s ease !important;
    margin: 0 !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
    background-color: var(--wa-surface-hover) !important;
}}

/* Hide the default circular radio dot inside sidebar nav */
[data-testid="stSidebar"] [data-testid="stRadio"] label > div:first-child {{
    display: none !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label p {{
    font-size: 0.875rem !important;
    font-weight: 500 !important;
    color: var(--wa-text-secondary) !important;
    margin: 0 !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
    background-color: var(--wa-accent-soft) !important;
    border-color: var(--wa-accent-border) !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p {{
    color: var(--wa-accent) !important;
    font-weight: 600 !important;
}}

/* Sidebar brand */
.wa-brand {{
    display: flex;
    align-items: center;
    gap: 0.65rem;
    padding: 0.25rem 0.2rem 0.85rem 0.2rem;
}}
.wa-brand-mark {{
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: var(--wa-accent-soft);
    border: 1px solid var(--wa-accent-border);
    display: flex;
    align-items: center;
    justify-content: center;
    color: var(--wa-accent);
    flex-shrink: 0;
}}
.wa-brand-title {{
    font-size: 0.96rem;
    font-weight: 700;
    color: var(--wa-text);
    line-height: 1.2;
    letter-spacing: -0.02em;
}}
.wa-brand-sub {{
    font-size: 0.72rem;
    color: var(--wa-text-secondary);
    line-height: 1.2;
    margin-top: 2px;
}}

.wa-sidebar-section-label {{
    font-size: 0.68rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--wa-text-muted);
    padding: 0.35rem 0.45rem 0.3rem 0.45rem;
}}

.wa-sidebar-mode-card {{
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius-sm);
    padding: 0.55rem 0.7rem;
    margin-bottom: 0.25rem;
}}
.wa-sidebar-mode-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem;
}}
.wa-sidebar-mode-name {{
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--wa-text);
}}
.wa-sidebar-mode-meta {{
    font-size: 0.72rem;
    color: var(--wa-text-secondary);
    margin-top: 2px;
}}

.wa-sidebar-status {{
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius-sm);
    padding: 0.65rem 0.75rem;
    font-size: 0.78rem;
    color: var(--wa-text-secondary);
}}
.wa-status-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.2rem 0;
}}
.wa-status-row-label {{
    color: var(--wa-text-secondary);
    font-weight: 500;
}}
.wa-status-row-val {{
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font-weight: 600;
    font-size: 0.74rem;
    color: var(--wa-text);
}}
.wa-sidebar-foot-note {{
    margin-top: 0.45rem;
    padding-top: 0.45rem;
    border-top: 1px solid var(--wa-border-subtle);
    font-size: 0.7rem;
    color: var(--wa-text-muted);
    line-height: 1.4;
}}

/* ============================================================
   Native Streamlit Widgets — Consistent Dark & Light Surfaces
   ============================================================ */
/* Buttons */
[data-testid="stButton"] > button,
[data-testid="stFormSubmitButton"] > button,
[data-testid="stDownloadButton"] > button {{
    border-radius: var(--wa-radius-sm) !important;
    font-weight: 600 !important;
    font-size: 0.855rem !important;
    padding: 0.48rem 0.95rem !important;
    border: 1px solid var(--wa-border) !important;
    background-color: var(--wa-surface) !important;
    color: var(--wa-text) !important;
    transition: background-color 0.12s ease, border-color 0.12s ease !important;
    box-shadow: none !important;
}}

[data-testid="stButton"] > button:hover:not(:disabled),
[data-testid="stFormSubmitButton"] > button:hover:not(:disabled),
[data-testid="stDownloadButton"] > button:hover:not(:disabled) {{
    background-color: var(--wa-surface-hover) !important;
    border-color: var(--wa-text-muted) !important;
    color: var(--wa-text) !important;
}}

[data-testid="stButton"] > button[kind="primary"],
[data-testid="stFormSubmitButton"] > button[kind="primary"] {{
    background-color: var(--wa-accent) !important;
    border-color: var(--wa-accent) !important;
    color: var(--wa-accent-text) !important;
}}

[data-testid="stButton"] > button[kind="primary"]:hover:not(:disabled),
[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover:not(:disabled) {{
    background-color: var(--wa-accent-hover) !important;
    border-color: var(--wa-accent-hover) !important;
    color: var(--wa-accent-text) !important;
}}

[data-testid="stButton"] > button:disabled,
[data-testid="stFormSubmitButton"] > button:disabled {{
    opacity: 0.42 !important;
    cursor: not-allowed !important;
}}

/* Inputs, Textareas, Selectboxes, Number inputs */
[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stTextArea"] textarea {{
    background-color: var(--wa-surface-elevated) !important;
    color: var(--wa-text) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius-sm) !important;
    font-size: 0.88rem !important;
}}

[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {{
    color: var(--wa-text-muted) !important;
}}

[data-testid="stTextInput"] input:focus,
[data-testid="stNumberInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {{
    border-color: var(--wa-accent) !important;
    box-shadow: 0 0 0 2px var(--wa-accent-soft) !important;
}}

[data-testid="stSelectbox"] > div > div,
[data-testid="stMultiSelect"] > div > div {{
    background-color: var(--wa-surface-elevated) !important;
    color: var(--wa-text) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius-sm) !important;
}}

[data-testid="stSelectbox"] span,
[data-testid="stMultiSelect"] span {{
    color: var(--wa-text) !important;
}}

/* Forms & bordered containers */
[data-testid="stForm"] {{
    background-color: var(--wa-surface) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius) !important;
    padding: 1.15rem 1.25rem !important;
}}

/* File uploader */
[data-testid="stFileUploaderDropzone"] {{
    background-color: var(--wa-surface) !important;
    border: 1px dashed var(--wa-border) !important;
    border-radius: var(--wa-radius) !important;
    padding: 1.1rem !important;
}}
[data-testid="stFileUploaderDropzone"]:hover {{
    border-color: var(--wa-accent) !important;
    background-color: var(--wa-accent-soft) !important;
}}
[data-testid="stFileUploaderDropzone"] small,
[data-testid="stFileUploaderDropzone"] span {{
    color: var(--wa-text-secondary) !important;
}}

/* Tabs */
[data-testid="stTabs"] [role="tablist"] {{
    gap: 0.35rem;
    border-bottom: 1px solid var(--wa-border) !important;
    padding-bottom: 0;
}}
[data-testid="stTabs"] button[role="tab"] {{
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    padding: 0.55rem 0.9rem !important;
    color: var(--wa-text-secondary) !important;
    font-weight: 500 !important;
    font-size: 0.875rem !important;
}}
[data-testid="stTabs"] button[role="tab"]:hover {{
    color: var(--wa-text) !important;
}}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
    color: var(--wa-accent) !important;
    border-bottom-color: var(--wa-accent) !important;
    font-weight: 600 !important;
}}

/* Expanders */
[data-testid="stExpander"] {{
    background-color: var(--wa-surface) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius) !important;
    overflow: hidden;
}}
[data-testid="stExpander"] summary {{
    color: var(--wa-text) !important;
    font-weight: 600 !important;
    font-size: 0.88rem !important;
}}

/* Metrics */
[data-testid="stMetric"] {{
    background-color: var(--wa-surface) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius) !important;
    padding: 0.85rem 1rem !important;
}}
[data-testid="stMetricLabel"] p {{
    color: var(--wa-text-secondary) !important;
    font-size: 0.76rem !important;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    font-weight: 600 !important;
}}
[data-testid="stMetricValue"] {{
    color: var(--wa-text) !important;
    font-size: 1.4rem !important;
    font-weight: 700 !important;
}}

/* Dataframes & JSON */
[data-testid="stDataFrame"] {{
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius) !important;
    overflow: hidden;
}}
[data-testid="stJson"] {{
    background-color: var(--wa-surface) !important;
    border: 1px solid var(--wa-border) !important;
    border-radius: var(--wa-radius) !important;
    padding: 0.75rem 1rem !important;
}}

/* Progress bar */
[data-testid="stProgress"] > div > div > div > div {{
    background-color: var(--wa-accent) !important;
}}

/* Alerts */
[data-testid="stAlert"] {{
    border-radius: var(--wa-radius-sm) !important;
    border: 1px solid var(--wa-border) !important;
    background-color: var(--wa-surface) !important;
}}
[data-testid="stAlert"] p {{
    color: var(--wa-text) !important;
}}

/* ============================================================
   Custom Design System Components
   ============================================================ */
/* Page Header */
.wa-page-header {{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
    padding-bottom: 0.9rem;
    margin-bottom: 1.15rem;
    border-bottom: 1px solid var(--wa-border);
}}
.wa-page-eyebrow {{
    font-size: 0.7rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: var(--wa-accent);
    margin-bottom: 0.25rem;
}}
.wa-page-title {{
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--wa-text);
    line-height: 1.25;
    letter-spacing: -0.025em;
    margin: 0;
}}
.wa-page-desc {{
    font-size: 0.9rem;
    color: var(--wa-text-secondary);
    margin: 0.3rem 0 0 0;
    max-width: 780px;
    line-height: 1.45;
}}

/* Section Heading */
.wa-section-heading {{
    margin: 1.25rem 0 0.65rem 0;
}}
.wa-section-title {{
    font-size: 1.02rem;
    font-weight: 650;
    color: var(--wa-text);
    letter-spacing: -0.015em;
    margin: 0;
}}
.wa-section-sub {{
    font-size: 0.82rem;
    color: var(--wa-text-secondary);
    margin: 0.15rem 0 0 0;
}}

/* Status dot & badges */
.wa-dot {{
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    flex-shrink: 0;
}}
.wa-dot-success {{ background: var(--wa-success); }}
.wa-dot-warning {{ background: var(--wa-warning); }}
.wa-dot-error   {{ background: var(--wa-error); }}
.wa-dot-info    {{ background: var(--wa-info); }}
.wa-dot-accent  {{ background: var(--wa-accent); }}
.wa-dot-neutral {{ background: var(--wa-text-muted); }}

.wa-badge {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.24rem 0.62rem;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 600;
    border: 1px solid var(--wa-border);
    white-space: nowrap;
    line-height: 1.2;
}}
.wa-badge-success {{ background: var(--wa-success-soft); border-color: var(--wa-success-border); color: var(--wa-success-text); }}
.wa-badge-warning {{ background: var(--wa-warning-soft); border-color: var(--wa-warning-border); color: var(--wa-warning-text); }}
.wa-badge-error   {{ background: var(--wa-error-soft);   border-color: var(--wa-error-border);   color: var(--wa-error-text); }}
.wa-badge-info    {{ background: var(--wa-info-soft);    border-color: var(--wa-info-border);    color: var(--wa-info-text); }}
.wa-badge-accent  {{ background: var(--wa-accent-soft);  border-color: var(--wa-accent-border);  color: var(--wa-accent); }}
.wa-badge-neutral {{ background: var(--wa-surface-elevated); border-color: var(--wa-border); color: var(--wa-text-secondary); }}

/* KPI Card */
.wa-kpi-card {{
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius);
    padding: 0.9rem 1.05rem;
    box-shadow: var(--wa-shadow-sm);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-sizing: border-box;
    width: 100%;
    min-height: 118px;
    height: 100%;
    overflow: hidden;
    transition: border-color 0.15s ease;
    margin-bottom: 0.5rem;
}}
.wa-kpi-card-compact {{
    min-height: 82px;
    padding: 0.8rem 0.95rem;
}}
.wa-kpi-main {{
    display: flex;
    flex-direction: column;
    min-width: 0;
}}
.wa-kpi-card:hover {{
    border-color: var(--wa-text-muted);
}}
.wa-kpi-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.4rem;
    min-height: 16px;
}}
.wa-kpi-label {{
    font-size: 0.72rem;
    font-weight: 600;
    color: var(--wa-text-secondary);
    text-transform: uppercase;
    letter-spacing: 0.045em;
    line-height: 1.25;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}}
.wa-kpi-value {{
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--wa-text);
    margin-top: 0.35rem;
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
    overflow-wrap: anywhere;
}}
.wa-kpi-value-sm {{
    font-size: 1.32rem;
    margin-top: 0.3rem;
}}
.wa-kpi-note {{
    font-size: 0.76rem;
    color: var(--wa-text-muted);
    margin-top: 0.25rem;
    line-height: 1.35;
    overflow-wrap: anywhere;
}}
.wa-kpi-note-empty {{
    visibility: hidden;
    user-select: none;
}}
.wa-kpi-accent-bar {{
    width: 100%;
    height: 2px;
    border-radius: 2px;
    margin-top: 0.65rem;
    flex-shrink: 0;
    opacity: 0.85;
}}

/* Mode Comparison Cards */
.wa-mode-card {{
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius);
    padding: 1rem 1.15rem;
    box-shadow: var(--wa-shadow-sm);
    height: 100%;
}}
.wa-mode-card-active {{
    border-color: var(--wa-accent-border);
    box-shadow: 0 0 0 1px var(--wa-accent-border);
}}
.wa-mode-card-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-bottom: 0.45rem;
}}
.wa-mode-card-title {{
    font-size: 0.96rem;
    font-weight: 650;
    color: var(--wa-text);
}}
.wa-mode-card-sub {{
    font-size: 0.82rem;
    color: var(--wa-text-secondary);
    line-height: 1.45;
    margin-bottom: 0.6rem;
}}
.wa-mode-list {{
    margin: 0;
    padding-left: 1.05rem;
    font-size: 0.8rem;
    color: var(--wa-text-secondary);
    line-height: 1.55;
}}

/* Callout Banners */
.wa-callout {{
    display: flex;
    align-items: flex-start;
    gap: 0.65rem;
    border-radius: var(--wa-radius-sm);
    padding: 0.72rem 0.95rem;
    font-size: 0.855rem;
    line-height: 1.45;
    margin: 0.4rem 0 0.9rem 0;
    border: 1px solid var(--wa-border);
}}
.wa-callout-icon {{
    flex-shrink: 0;
    margin-top: 1px;
}}
.wa-callout-title {{
    font-weight: 650;
    margin-bottom: 0.15rem;
}}
.wa-callout-info {{
    background: var(--wa-info-soft);
    border-color: var(--wa-info-border);
    color: var(--wa-info-text);
}}
.wa-callout-warning {{
    background: var(--wa-warning-soft);
    border-color: var(--wa-warning-border);
    color: var(--wa-warning-text);
}}
.wa-callout-success {{
    background: var(--wa-success-soft);
    border-color: var(--wa-success-border);
    color: var(--wa-success-text);
}}
.wa-callout-error {{
    background: var(--wa-error-soft);
    border-color: var(--wa-error-border);
    color: var(--wa-error-text);
}}

/* Workflow Stepper */
.wa-stepper {{
    display: flex;
    align-items: center;
    gap: 0.35rem;
    flex-wrap: wrap;
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius);
    padding: 0.55rem 0.8rem;
    margin-bottom: 1rem;
}}
.wa-step {{
    display: inline-flex;
    align-items: center;
    gap: 0.38rem;
    font-size: 0.76rem;
    font-weight: 500;
    color: var(--wa-text-muted);
    padding: 0.18rem 0.45rem;
    border-radius: 6px;
}}
.wa-step-num {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    font-size: 0.68rem;
    font-weight: 700;
    background: var(--wa-surface-elevated);
    border: 1px solid var(--wa-border);
    color: var(--wa-text-secondary);
}}
.wa-step-done {{
    color: var(--wa-success-text);
}}
.wa-step-done .wa-step-num {{
    background: var(--wa-success-soft);
    border-color: var(--wa-success-border);
    color: var(--wa-success);
}}
.wa-step-active {{
    color: var(--wa-text);
    background: var(--wa-accent-soft);
    font-weight: 600;
}}
.wa-step-active .wa-step-num {{
    background: var(--wa-accent);
    border-color: var(--wa-accent);
    color: var(--wa-accent-text);
}}
.wa-step-sep {{
    color: var(--wa-text-muted);
    font-size: 0.75rem;
    user-select: none;
}}

/* WhatsApp Chat Preview Container */
.wa-chat-shell {{
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius);
    overflow: hidden;
    background: var(--wa-canvas);
    margin: 0.5rem 0 0.75rem 0;
    box-shadow: var(--wa-shadow-sm);
}}
.wa-chat-header {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.55rem 0.85rem;
    background: var(--wa-wa-header);
    border-bottom: 1px solid var(--wa-border-subtle);
}}
.wa-chat-contact {{
    display: flex;
    align-items: center;
    gap: 0.55rem;
}}
.wa-chat-avatar {{
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: var(--wa-accent-soft);
    border: 1px solid var(--wa-accent-border);
    color: var(--wa-accent);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.76rem;
    font-weight: 700;
}}
.wa-chat-name {{
    font-size: 0.84rem;
    font-weight: 600;
    color: var(--wa-text);
    line-height: 1.15;
}}
.wa-chat-sub {{
    font-size: 0.71rem;
    color: var(--wa-text-secondary);
}}
.wa-chat-body {{
    padding: 1rem 1rem 1.05rem 1rem;
    display: flex;
    justify-content: flex-end;
}}
.wa-chat-bubble {{
    max-width: 88%;
    min-width: 180px;
    background: var(--wa-bubble);
    color: var(--wa-bubble-text);
    border-radius: 10px 2px 10px 10px;
    padding: 0.65rem 0.85rem 0.45rem 0.85rem;
    font-size: 0.9rem;
    line-height: 1.5;
    white-space: pre-wrap;
    word-break: break-word;
    box-shadow: 0 1px 1px rgba(0, 0, 0, 0.16);
}}
.wa-chat-meta {{
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 0.35rem;
    font-size: 0.68rem;
    color: var(--wa-bubble-meta);
    margin-top: 0.35rem;
}}

/* Simple preview bubble fallback */
.wa-preview-box {{
    background: var(--wa-surface-elevated);
    border: 1px solid var(--wa-accent-border);
    border-left: 3px solid var(--wa-accent);
    border-radius: var(--wa-radius-sm);
    padding: 0.8rem 0.95rem;
    color: var(--wa-text);
    white-space: pre-wrap;
    font-size: 0.9rem;
    line-height: 1.5;
    margin: 0.4rem 0 0.75rem 0;
}}

/* Empty state card */
.wa-empty-state {{
    background: var(--wa-surface);
    border: 1px dashed var(--wa-border);
    border-radius: var(--wa-radius);
    padding: 1.85rem 1.5rem;
    text-align: center;
    margin: 0.6rem 0;
}}
.wa-empty-icon {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    border-radius: 10px;
    background: var(--wa-surface-elevated);
    border: 1px solid var(--wa-border);
    color: var(--wa-text-secondary);
    margin-bottom: 0.65rem;
}}
.wa-empty-title {{
    font-size: 0.96rem;
    font-weight: 650;
    color: var(--wa-text);
    margin-bottom: 0.25rem;
}}
.wa-empty-desc {{
    font-size: 0.84rem;
    color: var(--wa-text-secondary);
    max-width: 520px;
    margin: 0 auto;
    line-height: 1.45;
}}

/* Surface summary card */
.wa-surface-card {{
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius);
    padding: 0.95rem 1.1rem;
    height: 100%;
}}
.wa-kv-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.36rem 0;
    border-bottom: 1px solid var(--wa-border-subtle);
    font-size: 0.84rem;
}}
.wa-kv-row:last-child {{
    border-bottom: none;
}}
.wa-kv-key {{
    color: var(--wa-text-secondary);
    font-weight: 500;
}}
.wa-kv-val {{
    color: var(--wa-text);
    font-weight: 600;
    text-align: right;
    word-break: break-all;
}}

/* Placeholder token chips */
.wa-chip-group {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.38rem;
    margin: 0.25rem 0 0.75rem 0;
}}
.wa-chip {{
    display: inline-flex;
    align-items: center;
    padding: 0.22rem 0.55rem;
    border-radius: 6px;
    font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    font-size: 0.78rem;
    font-weight: 500;
    background: var(--wa-surface-elevated);
    border: 1px solid var(--wa-border);
    color: var(--wa-accent);
}}

/* Safeguard checklist */
.wa-check-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 0.65rem;
    margin-top: 0.35rem;
}}
.wa-check-item {{
    background: var(--wa-surface);
    border: 1px solid var(--wa-border);
    border-radius: var(--wa-radius-sm);
    padding: 0.7rem 0.85rem;
    font-size: 0.82rem;
    color: var(--wa-text-secondary);
    line-height: 1.4;
}}
.wa-check-item strong {{
    display: block;
    color: var(--wa-text);
    margin-bottom: 0.15rem;
    font-size: 0.84rem;
}}
</style>
"""


def inject_styles(theme: str = "dark") -> None:
    """Inject the centralized theme stylesheet into the Streamlit page."""
    st.markdown(build_css(theme), unsafe_allow_html=True)
