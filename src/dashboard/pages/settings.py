"""Settings page: theme preference, runtime diagnostics, security checklist, log viewer (redacted)."""

from __future__ import annotations

import streamlit as st

from src.config.settings import AppSettings
from src.core.security import mask_secret, redact_sensitive_text
from src.dashboard.components import _render_html, empty_state, kv_card, page_header, section_heading
from src.db.repository import Repository


def render(app_settings: AppSettings, repo: Repository) -> None:
    page_header(
        "Settings & Security Diagnostics",
        "Manage dashboard theme, inspect local configuration and encrypted credential status, and view redacted application logs.",
        eyebrow="System & Security",
        badge_label=app_settings.app_env.upper(),
        badge_tone="info",
    )

    eff = app_settings.get_effective_meta_credentials()

    section_heading("Appearance", "Switch between the default Dark SaaS theme and Light theme.")
    current_theme = st.session_state.get("ui_theme", "dark")
    chosen_theme = st.radio(
        "Dashboard Theme",
        options=["dark", "light"],
        index=0 if current_theme == "dark" else 1,
        format_func=lambda v: "Dark Theme (#0D1117 — Default)" if v == "dark" else "Light Theme (#F8FAFC)",
        horizontal=True,
    )
    if chosen_theme != current_theme:
        st.session_state["ui_theme"] = chosen_theme
        repo.set_setting("ui_theme", chosen_theme)
        st.rerun()

    section_heading("Environment & Security Status", "Sensitive tokens are masked and never rendered in plaintext.")
    c1, c2 = st.columns(2)
    with c1:
        kv_card(
            [
                ("Environment", app_settings.app_env),
                ("Default Country Code", app_settings.default_country_code),
                ("Encrypted Creds File", "Present" if app_settings.resolved_credentials_file.exists() else "Not created"),
                ("Meta Token Configured", "Yes" if eff["access_token"] else "No"),
                ("Meta Token (Masked)", mask_secret(eff["access_token"]) if eff["access_token"] else "—"),
                ("Graph API Version", eff["graph_api_version"]),
            ]
        )
    with c2:
        kv_card(
            [
                ("Database URL", app_settings.resolved_database_url),
                ("Session Directory", str(app_settings.resolved_session_dir)),
                ("Webhook Endpoint", f"http://{app_settings.webhook_host}:{app_settings.webhook_port}/webhook"),
                ("Playwright Headless", "True" if app_settings.playwright_headless else "False"),
                ("Per-Message Delay", f"{app_settings.playwright_per_message_delay_seconds}s"),
                ("Log File", str(app_settings.resolved_log_file)),
            ]
        )

    section_heading("Recent Application Logs", "Last 80 lines with Bearer tokens, secrets, and phone numbers redacted.")
    log_path = app_settings.resolved_log_file
    if not log_path.exists():
        empty_state(
            "No log file generated yet",
            "Runtime events appear here automatically once operations run. Sensitive data is redacted before logging.",
            icon="file",
        )
    else:
        try:
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
            redacted = "\n".join(redact_sensitive_text(line) for line in lines)
            st.code(redacted or "(empty log)", language="log")
        except OSError as exc:
            st.error(f"Could not read log file: {exc}")

    section_heading("Privacy & Compliance Safeguards")
    _render_html(
        '<div class="wa-check-grid">'
        '<div class="wa-check-item"><strong>No automatic sends on startup</strong>Every real campaign requires explicit consent verification and pre-send confirmation.</div>'
        '<div class="wa-check-item"><strong>No automatic mode switching</strong>Switching between Mode A (Playwright) and Mode B (Meta API) always requires manual confirmation.</div>'
        '<div class="wa-check-item"><strong>Encrypted local credentials</strong>Meta tokens are stored in Fernet-encrypted storage (chmod 0600) and masked in the UI.</div>'
        '<div class="wa-check-item"><strong>Git exclusions enforced</strong>.env, SQLite DBs, credentials.enc, .secret.key, browser sessions, and logs are ignored.</div>'
        '<div class="wa-check-item"><strong>Phone masking in logs</strong>Recipient phone numbers are redacted inside rotating application log files.</div>'
        '<div class="wa-check-item"><strong>Duplicate-send prevention</strong>SHA-256 (campaign_uid, recipient_e164) idempotency keys block blind retries of uncertain outcomes.</div>'
        "</div>"
    )
