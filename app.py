"""Streamlit entrypoint for the Dual-Mode WhatsApp Message Automation System."""

from __future__ import annotations

import streamlit as st

from src.config.settings import get_settings, load_default_pricing
from src.core.logging_setup import setup_logging
from src.core.models import PricingConfig, SendingMode
from src.dashboard.components import ICONS, _render_html
from src.dashboard.pages import (
    composer,
    connection,
    contacts,
    cost_calculator,
    history,
    opt_out,
    overview,
    settings as settings_page,
    templates,
)
from src.dashboard.styles import inject_styles
from src.db.database import DatabaseManager
from src.db.repository import Repository
from src.senders.playwright_sender import get_persistent_playwright_sender

st.set_page_config(
    page_title="WA Automation — Dual Mode",
    page_icon="💬",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_services() -> tuple:
    app_settings = get_settings()
    setup_logging(app_settings.resolved_log_file, level=app_settings.app_log_level)

    if "db_manager" not in st.session_state:
        db = DatabaseManager(app_settings.resolved_database_url)
        db.init_db()
        st.session_state["db_manager"] = db
        st.session_state["repository"] = Repository(db)

    repo: Repository = st.session_state["repository"]

    if "pricing_config" not in st.session_state:
        saved_pricing = repo.get_setting("pricing_config")
        if saved_pricing:
            try:
                st.session_state["pricing_config"] = PricingConfig(**saved_pricing)
            except Exception:
                st.session_state["pricing_config"] = load_default_pricing()
        else:
            st.session_state["pricing_config"] = load_default_pricing()

    if "active_mode" not in st.session_state:
        # Mode A (Playwright WhatsApp Web) is ALWAYS the default when the app starts/restarts.
        # Manual switches to Mode B (Official Meta Cloud API) stay active across page navigations and Streamlit reruns.
        st.session_state["active_mode"] = SendingMode.PLAYWRIGHT_WEB.value

    if "ui_theme" not in st.session_state:
        saved_theme = repo.get_setting("ui_theme", "dark")
        st.session_state["ui_theme"] = saved_theme if saved_theme in ("dark", "light") else "dark"

    if "nav_page" not in st.session_state:
        st.session_state["nav_page"] = "Overview"

    if "meta_validated" not in st.session_state:
        st.session_state["meta_validated"] = False
    if "meta_status" not in st.session_state:
        st.session_state["meta_status"] = None
    if "meta_sender" not in st.session_state:
        st.session_state["meta_sender"] = None

    # Always bind to the process-wide singleton Playwright manager (survives reruns & tabs).
    st.session_state["playwright_sender"] = get_persistent_playwright_sender(
        session_dir=app_settings.resolved_session_dir,
        headless=app_settings.playwright_headless,
        slow_mo_ms=app_settings.playwright_slow_mo_ms,
        login_timeout_seconds=app_settings.playwright_login_timeout_seconds,
        action_timeout_seconds=app_settings.playwright_action_timeout_seconds,
        per_message_delay_seconds=app_settings.playwright_per_message_delay_seconds,
    )

    if "excel_report" not in st.session_state:
        st.session_state["excel_report"] = None

    return app_settings, repo


NAV_ITEMS = [
    ("Overview", "▦", overview.render),
    ("WhatsApp Connection", "⇄", connection.render),
    ("Contacts", "◎", contacts.render),
    ("Message Templates", "▤", templates.render),
    ("Message Composer", "↗", composer.render),
    ("Cost Calculator", "₹", cost_calculator.render),
    ("Campaign History", "◷", history.render),
    ("Opt-Out Management", "⊘", opt_out.render),
    ("Settings", "⚙", settings_page.render),
]
_NAV_LABELS = [label for label, _, _ in NAV_ITEMS]
_NAV_ICONS = {label: icon for label, icon, _ in NAV_ITEMS}


def main() -> None:
    app_settings, repo = _init_services()
    inject_styles(st.session_state.get("ui_theme", "dark"))

    with st.sidebar:
        _render_html(
            f'<div class="wa-brand">'
            f'<div class="wa-brand-mark">{ICONS["brand"]}</div>'
            f'<div><div class="wa-brand-title">WA Automation</div>'
            f'<div class="wa-brand-sub">Dual-Mode Console</div></div>'
            f"</div>"
        )

        active_mode = st.session_state["active_mode"]
        meta_ok = bool(st.session_state.get("meta_validated"))
        pw_sender = st.session_state["playwright_sender"]
        pw_status = pw_sender.validate_connection()
        pw_connected = bool(pw_status.connected)
        pw_saved = pw_sender.has_saved_session()

        if active_mode == SendingMode.META_API.value:
            mode_title = "Meta Cloud API"
            mode_sub = "Official API · Validated" if meta_ok else "Official API · Validation required"
            mode_dot = "success" if meta_ok else "warning"
        else:
            mode_title = "Playwright Web"
            if pw_connected:
                mode_sub = "Connected · Ready to send"
                mode_dot = "success"
            elif pw_saved:
                mode_sub = "Saved session · Browser closed"
                mode_dot = "warning"
            else:
                mode_sub = "Disconnected · QR required"
                mode_dot = "error"

        _render_html(
            f'<div class="wa-sidebar-mode-card">'
            f'<div class="wa-sidebar-mode-row">'
            f'<span class="wa-sidebar-mode-name">{mode_title}</span>'
            f'<span class="wa-dot wa-dot-{mode_dot}"></span>'
            f"</div>"
            f'<div class="wa-sidebar-mode-meta">{mode_sub}</div>'
            f"</div>"
        )

        st.markdown('<div class="wa-sidebar-section-label">Workspace</div>', unsafe_allow_html=True)

        pending_page = st.session_state.pop("_pending_nav_page", None)
        if pending_page in _NAV_LABELS:
            st.session_state["nav_page"] = pending_page

        if st.session_state.get("nav_page") not in _NAV_LABELS:
            st.session_state["nav_page"] = "Overview"

        selected_page = st.radio(
            "Navigation",
            options=_NAV_LABELS,
            format_func=lambda lbl: f"{_NAV_ICONS.get(lbl, '•')}   {lbl}",
            key="nav_page",
            label_visibility="collapsed",
        )

        st.markdown('<div class="wa-sidebar-section-label" style="margin-top:0.85rem;">Connection Status</div>', unsafe_allow_html=True)
        meta_dot = "success" if meta_ok else "error"
        meta_txt = "Validated" if meta_ok else "Unvalidated"
        if pw_connected:
            pw_dot, pw_txt = "success", "Connected"
        elif pw_saved:
            pw_dot, pw_txt = "warning", "Session saved"
        else:
            pw_dot, pw_txt = "error", "Disconnected"
        _render_html(
            f'<div class="wa-sidebar-status">'
            f'<div class="wa-status-row"><span class="wa-status-row-label">Meta API</span>'
            f'<span class="wa-status-row-val"><span class="wa-dot wa-dot-{meta_dot}"></span>{meta_txt}</span></div>'
            f'<div class="wa-status-row"><span class="wa-status-row-label">Playwright</span>'
            f'<span class="wa-status-row-val"><span class="wa-dot wa-dot-{pw_dot}"></span>{pw_txt}</span></div>'
            f'<div class="wa-sidebar-foot-note">No automatic sends on startup. Mode switching is always manual.</div>'
            f"</div>"
        )

        st.markdown('<div class="wa-sidebar-section-label" style="margin-top:0.7rem;">Appearance</div>', unsafe_allow_html=True)
        current_theme = st.session_state.get("ui_theme", "dark")
        is_light = st.toggle(
            "Light theme",
            value=(current_theme == "light"),
            key="sidebar_theme_toggle",
        )
        new_theme = "light" if is_light else "dark"
        if new_theme != current_theme:
            st.session_state["ui_theme"] = new_theme
            repo.set_setting("ui_theme", new_theme)
            st.rerun()

    for label, _, renderer in NAV_ITEMS:
        if label == selected_page:
            renderer(app_settings, repo)
            break


if __name__ == "__main__":
    main()
