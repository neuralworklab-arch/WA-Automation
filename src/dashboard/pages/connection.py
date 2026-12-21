"""WhatsApp Connection page: independent configuration for Mode A (Playwright) and Mode B (Meta API)."""

from __future__ import annotations

import streamlit as st

from src.config.settings import AppSettings
from src.core.models import SendingMode
from src.core.security import mask_secret
from src.dashboard.components import (
    _render_html,
    info_banner,
    kv_card,
    mode_card,
    navigate_to,
    page_header,
    section_heading,
    success_banner,
    warning_banner,
    workflow_stepper,
)
from src.db.repository import Repository
from src.messaging.templates import TemplateService
from src.senders.meta_client import MetaCloudAPISender


def render(app_settings: AppSettings, repo: Repository) -> None:
    current_mode = st.session_state.get("active_mode", SendingMode.PLAYWRIGHT_WEB.value)
    meta_ok = bool(st.session_state.get("meta_validated"))
    pw_sender = st.session_state["playwright_sender"]
    pw_status = pw_sender.validate_connection()
    pw_connected = bool(pw_status.connected)
    pw_saved = pw_sender.has_saved_session()

    if current_mode == SendingMode.PLAYWRIGHT_WEB.value:
        badge_lbl = "Active: Playwright Web · Connected" if pw_connected else "Active: Playwright Web · Disconnected"
        badge_tn = "success" if pw_connected else "warning"
    else:
        badge_lbl = "Active: Meta API · Validated" if meta_ok else "Active: Meta API · Unvalidated"
        badge_tn = "success" if meta_ok else "warning"

    page_header(
        "WhatsApp Connection",
        "Configure and validate Mode A (Playwright WhatsApp Web) or Mode B (Official Meta Cloud API) independently.",
        eyebrow="Channel Setup",
        badge_label=badge_lbl,
        badge_tone=badge_tn,
    )

    workflow_stepper(0)

    section_heading(
        "Select Active Sending Mode",
        "Mode A (Playwright) is selected by default on startup. The application never switches modes automatically.",
    )

    mc1, mc2 = st.columns(2)
    with mc1:
        mode_card(
            "Mode A — Playwright WhatsApp Web (Default)",
            "Primary default mode using a persistent local Chromium session with QR authentication.",
            badge_label="Active" if current_mode == SendingMode.PLAYWRIGHT_WEB.value else "Standby",
            badge_tone="success" if (current_mode == SendingMode.PLAYWRIGHT_WEB.value and pw_connected) else ("warning" if current_mode == SendingMode.PLAYWRIGHT_WEB.value else "neutral"),
            is_active=(current_mode == SendingMode.PLAYWRIGHT_WEB.value),
            bullets=[
                "No Meta API credentials required",
                "Persistent Chromium worker survives page navigation",
                "Unofficial — strictly for consenting test recipients",
            ],
        )
    with mc2:
        mode_card(
            "Mode B — Official Meta WhatsApp Cloud API (Optional)",
            "Official Graph API integration with encrypted credentials, template governance, and webhook receipts.",
            badge_label="Active" if current_mode == SendingMode.META_API.value else "Standby",
            badge_tone="success" if (current_mode == SendingMode.META_API.value and meta_ok) else ("accent" if current_mode == SendingMode.META_API.value else "neutral"),
            is_active=(current_mode == SendingMode.META_API.value),
            bullets=[
                "Sending locked until credentials pass live validation",
                "Supports Utility, Marketing, Auth & Service categories",
                "Recommended for production campaign automation",
            ],
        )

    sel_col, btn_col = st.columns([3, 1])
    mode_options = [SendingMode.PLAYWRIGHT_WEB.value, SendingMode.META_API.value]
    with sel_col:
        chosen_mode = st.radio(
            "Sending Mode",
            options=mode_options,
            index=mode_options.index(current_mode),
            format_func=lambda v: (
                "Mode A — Playwright WhatsApp Web (Default)"
                if v == SendingMode.PLAYWRIGHT_WEB.value
                else "Mode B — Official Meta WhatsApp Cloud API (Optional)"
            ),
            horizontal=True,
            label_visibility="collapsed",
        )
    with btn_col:
        if chosen_mode != current_mode:
            if st.button("Confirm Mode Switch", type="primary", use_container_width=True):
                st.session_state["active_mode"] = chosen_mode
                st.success("Active sending mode updated.")
                st.rerun()

    st.divider()
    tab_pw, tab_meta = st.tabs(
        ["Mode A: Playwright WhatsApp Web (Default)", "Mode B: Official Meta Cloud API (Optional)"]
    )

    with tab_meta:
        info_banner(
            "Credentials are stored locally in an encrypted file (data/credentials.enc, chmod 0600) excluded from Git. "
            "Meta sending stays disabled until connection validation succeeds.",
            title="Encrypted Local Credential Storage",
        )
        effective = app_settings.get_effective_meta_credentials()

        kv_card(
            [
                ("Validation Status", "Validated & Ready" if meta_ok else "Not Validated"),
                (
                    "Stored Access Token",
                    mask_secret(effective["access_token"]) if effective["access_token"] else "Not configured",
                ),
                ("Phone Number ID", effective["phone_number_id"] or "Not configured"),
                ("WABA ID", effective["waba_id"] or "Not configured"),
                ("Graph API Version", effective["graph_api_version"] or "v27.0"),
            ]
        )

        section_heading("Meta API Credentials", "Leave secret inputs blank to preserve already-saved encrypted values.")
        with st.form("meta_config_form"):
            access_token = st.text_input(
                "Meta Access Token (leave blank to keep existing stored token)",
                value="",
                type="password",
                help="Never logged or displayed in plaintext.",
                placeholder="EAA...",
            )
            col1, col2 = st.columns(2)
            with col1:
                phone_number_id = st.text_input(
                    "Phone Number ID",
                    value=effective["phone_number_id"],
                    placeholder="e.g., 104928374650192",
                )
                graph_version = st.text_input(
                    "Graph API Version",
                    value=effective["graph_api_version"] or "v27.0",
                    placeholder="v27.0",
                )
            with col2:
                waba_id = st.text_input(
                    "WhatsApp Business Account (WABA) ID",
                    value=effective["waba_id"],
                    placeholder="e.g., 203948576102938",
                )
                webhook_verify = st.text_input(
                    "Webhook Verify Token (optional)",
                    value=effective["webhook_verify_token"],
                    type="password",
                    placeholder="Custom handshake secret",
                )
            app_secret = st.text_input(
                "Meta App Secret (for X-Hub-Signature-256 webhook verification)",
                value="",
                type="password",
                help="Leave blank to keep existing value.",
                placeholder="Used to verify incoming webhook signatures",
            )
            save_clicked = st.form_submit_button("Save Credentials Securely", type="primary")

        if save_clicked:
            new_creds = {
                "access_token": access_token.strip() or effective["access_token"],
                "phone_number_id": phone_number_id.strip(),
                "waba_id": waba_id.strip(),
                "graph_api_version": graph_version.strip() or "v27.0",
                "webhook_verify_token": webhook_verify.strip() or effective["webhook_verify_token"],
                "app_secret": app_secret.strip() or effective["app_secret"],
            }
            app_settings.save_meta_credentials(new_creds)
            # Invalidate prior validation whenever config changes
            st.session_state["meta_validated"] = False
            st.session_state["meta_status"] = None
            st.session_state["meta_sender"] = None
            st.success("Meta credentials saved to encrypted local store. Please click Validate Meta Connection.")

        col_val, col_tpl, col_logout = st.columns(3)
        with col_val:
            if st.button("Validate Meta Connection", type="primary", use_container_width=True):
                eff = app_settings.get_effective_meta_credentials()
                sender = MetaCloudAPISender(
                    access_token=eff["access_token"],
                    phone_number_id=eff["phone_number_id"],
                    waba_id=eff["waba_id"],
                    graph_api_version=eff["graph_api_version"],
                    timeout_seconds=app_settings.meta_request_timeout_seconds,
                )
                with st.spinner("Validating with Meta Graph API..."):
                    status = sender.validate_connection()
                st.session_state["meta_sender"] = sender
                st.session_state["meta_status"] = status
                st.session_state["meta_validated"] = status.connected
                if status.connected:
                    st.success("Meta Cloud API validated successfully.")
                else:
                    st.error(f"Validation failed: {status.error}")

        with col_tpl:
            if st.button(
                "Sync Approved Templates",
                disabled=not st.session_state.get("meta_validated"),
                use_container_width=True,
            ):
                sender = st.session_state.get("meta_sender")
                if sender:
                    try:
                        with st.spinner("Fetching approved templates from WABA..."):
                            tpls = sender.fetch_approved_templates()
                        synced = TemplateService(repo).sync_meta_templates(tpls)
                        st.success(f"Synced {synced} approved Meta template(s).")
                    except Exception as exc:
                        st.error(f"Failed to fetch templates: {exc}")

        with col_logout:
            if st.button("Clear Meta Credentials", use_container_width=True):
                sender = st.session_state.get("meta_sender")
                if sender:
                    sender.logout()
                app_settings.get_credential_store().clear()
                st.session_state["meta_sender"] = None
                st.session_state["meta_status"] = None
                st.session_state["meta_validated"] = False
                st.warning("Local encrypted Meta credentials cleared and validation reset.")

        meta_status = st.session_state.get("meta_status")
        if meta_status and meta_status.connected:
            section_heading("Validated Account Details")
            st.json(meta_status.details)

        section_heading(
            "Webhook Delivery Tracking",
            "Run webhook_server.py behind an HTTPS tunnel to ingest verified delivery and read receipts.",
        )
        kv_card(
            [
                ("Local Listener Command", "python webhook_server.py"),
                ("Endpoint URL", f"http://{app_settings.webhook_host}:{app_settings.webhook_port}/webhook"),
                ("Signature Check", "X-Hub-Signature-256 (HMAC-SHA256)"),
            ]
        )

    with tab_pw:
        warning_banner(
            "Playwright WhatsApp Web automation is UNOFFICIAL. WhatsApp may update its UI and break selectors, or restrict accounts that automate messaging. "
            "Do NOT use anti-detection, ban bypass, or unsolicited bulk messaging. Use strictly with explicitly consenting test recipients.",
            title="Unofficial Browser Automation Warning",
        )
        info_banner(
            "Mode A (Playwright) operates completely independently — no Meta API credentials are required. Use Mode B (Official Meta Cloud API) for production campaigns.",
            title="Independent Mode",
        )

        # Live read-only check — never launches or closes Chromium
        if pw_connected:
            _render_html(
                '<div class="wa-callout wa-callout-success" style="flex-direction:column;gap:0.35rem;">'
                '<div style="font-weight:700;font-size:0.95rem;">✓ WhatsApp Connected</div>'
                '<div style="font-weight:600;font-size:0.88rem;">✓ Playwright Browser Control Active</div>'
                '<div style="font-weight:600;font-size:0.88rem;">✓ Connection Established — Ready to Send</div>'
                "</div>"
            )
            nav_c1, nav_c2 = st.columns(2)
            with nav_c1:
                if st.button("Proceed to Contacts →", type="primary", use_container_width=True):
                    navigate_to("Contacts")
            with nav_c2:
                if st.button("Go to Compose →", use_container_width=True):
                    navigate_to("Message Composer")
        else:
            _render_html(
                '<div class="wa-callout wa-callout-error">'
                '<div style="font-weight:650;">✗ WhatsApp Disconnected — Reconnection Required</div>'
                "</div>"
            )

        details = pw_status.details or {}
        kv_card(
            [
                ("Playwright Session Status", pw_status.label),
                ("Chromium Browser Running", "Yes" if details.get("browser_running") else "No"),
                ("Playwright Browser Control", "Active" if details.get("playwright_control_active") else "Inactive"),
                ("WhatsApp Authenticated", "Yes" if details.get("authenticated") else "No"),
                ("Local Session Saved", "Yes (persisted locally)" if pw_saved else "No"),
                ("Session Directory (Git-ignored)", str(pw_sender.session_dir)),
                ("Per-Message Delay", f"{pw_sender.per_message_delay_seconds:.1f}s"),
                ("Headless Mode", "Enabled" if pw_sender.headless else "Disabled (visible Chromium for QR scan)"),
            ]
        )
        if pw_status.error and not pw_connected:
            st.warning(pw_status.error)

        st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)

        # Hide Launch Chromium & QR Login whenever live connection is already active!
        if pw_connected:
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("Refresh Status", use_container_width=True):
                    st.rerun()
            with c2:
                if st.button("Cancel Login / Send", use_container_width=True):
                    pw_sender.cancel()
                    st.info("Cancellation signal sent.")
            with c3:
                if st.button("Secure Logout & Delete Session", use_container_width=True):
                    pw_sender.logout()
                    st.warning("Browser closed and local WhatsApp Web session directory deleted.")
                    st.rerun()
        elif pw_saved and not details.get("browser_running"):
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                if st.button("Restore Saved Session", type="primary", use_container_width=True):
                    with st.spinner("Reopening Chromium with saved session and verifying live auth..."):
                        res = pw_sender.restore_saved_session()
                    if res.connected:
                        st.success("✓ Saved WhatsApp Web session restored and verified!")
                        st.rerun()
                    else:
                        st.warning(f"{res.label}: {res.error or ''}")
            with c2:
                if st.button("Launch Chromium & QR Login", use_container_width=True):
                    with st.spinner("Chromium opened. Scan the QR code in WhatsApp Web on your phone..."):
                        res = pw_sender.start_qr_login()
                    if res.connected:
                        st.success("✓ WhatsApp Connected and session persisted locally.")
                        st.rerun()
                    else:
                        st.error(f"{res.label}: {res.error or ''}")
            with c3:
                if st.button("Refresh Status", use_container_width=True):
                    st.rerun()
            with c4:
                if st.button("Secure Logout & Delete Session", use_container_width=True):
                    pw_sender.logout()
                    st.warning("Browser closed and local WhatsApp Web session directory deleted.")
                    st.rerun()
        else:
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                if st.button("Launch Chromium & QR Login", type="primary", use_container_width=True):
                    with st.spinner("Chromium opened. Scan the QR code in WhatsApp Web on your phone..."):
                        res = pw_sender.start_qr_login()
                    if res.connected:
                        st.success("✓ WhatsApp Connected and session persisted locally.")
                        st.rerun()
                    else:
                        st.error(f"{res.label}: {res.error or ''}")
            with c2:
                if st.button("Refresh Status", use_container_width=True):
                    st.rerun()
            with c3:
                if st.button("Cancel Login / Send", use_container_width=True):
                    pw_sender.cancel()
                    st.info("Cancellation signal sent.")
            with c4:
                if st.button("Secure Logout & Delete Session", use_container_width=True):
                    pw_sender.logout()
                    st.warning("Browser closed and local WhatsApp Web session directory deleted.")
                    st.rerun()
