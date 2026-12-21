"""Overview dashboard page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config.settings import AppSettings
from src.core.models import SendingMode
from src.dashboard.components import (
    empty_state,
    info_banner,
    kpi_card,
    mode_card,
    navigate_to,
    page_header,
    section_heading,
    warning_banner,
    workflow_stepper,
)
from src.db.repository import Repository


def _compute_workflow_step(metrics: dict[str, int]) -> int:
    meta_ok = bool(st.session_state.get("meta_validated"))
    pw_saved = st.session_state["playwright_sender"].has_saved_session()
    connected = meta_ok or pw_saved
    has_excel = st.session_state.get("excel_report") is not None
    if metrics["total_campaigns"] > 0:
        return 7
    if has_excel:
        return 3
    if connected:
        return 1
    return 0


def render(app_settings: AppSettings, repo: Repository) -> None:
    metrics = repo.get_dashboard_metrics()
    active_mode = st.session_state.get("active_mode", SendingMode.PLAYWRIGHT_WEB.value)
    meta_ok = bool(st.session_state.get("meta_validated"))
    pw_sender = st.session_state["playwright_sender"]
    pw_status = pw_sender.validate_connection()
    pw_connected = bool(pw_status.connected)
    pw_saved = pw_sender.has_saved_session()

    if active_mode == SendingMode.META_API.value:
        badge_label = "Meta API · Validated" if meta_ok else "Meta API · Unvalidated"
        badge_tone = "success" if meta_ok else "warning"
    else:
        if pw_connected:
            badge_label = "Playwright · Connected"
            badge_tone = "success"
        elif pw_saved:
            badge_label = "Playwright · Session Saved"
            badge_tone = "warning"
        else:
            badge_label = "Playwright · Disconnected"
            badge_tone = "error"

    page_header(
        "Overview",
        "Operational snapshot across connection readiness, contacts, compliance controls, and verified message statuses.",
        eyebrow="Workspace Dashboard",
        badge_label=badge_label,
        badge_tone=badge_tone,
    )

    workflow_stepper(_compute_workflow_step(metrics))

    if active_mode == SendingMode.PLAYWRIGHT_WEB.value:
        if pw_connected:
            info_banner(
                "✓ WhatsApp Connected — Playwright Browser Control Active — Ready to Send. Use Official Meta Cloud API for production campaigns.",
                title="Playwright Web Connected",
            )
        else:
            warning_banner(
                "Active mode is Playwright WhatsApp Web (unofficial browser automation). Connect or restore your session in WhatsApp Connection before sending. Send only to explicitly consenting test recipients.",
                title="Unofficial Automation — Disconnected",
            )
    elif meta_ok:
        info_banner(
            "Official Meta Cloud API is validated and ready. Delivery and read counts update strictly from verified Meta webhook events.",
            title="Meta Cloud API Ready",
        )
    else:
        warning_banner(
            "Official Meta Cloud API is not validated yet. Meta sending remains disabled until credentials pass validation in WhatsApp Connection.",
            title="Validation Required",
        )

    # Top KPI row
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi_card(
            "Total Contacts",
            metrics["total_contacts"],
            f"{metrics['opted_in_contacts']} opted in",
            tone="accent",
            show_bar=True,
        )
    with c2:
        kpi_card(
            "Saved Templates",
            metrics["total_templates"],
            "Local & synced Meta templates",
            tone="info",
            show_bar=True,
        )
    with c3:
        kpi_card(
            "Total Campaigns",
            metrics["total_campaigns"],
            f"{metrics['total_messages']} message records",
            tone="success",
            show_bar=True,
        )
    with c4:
        kpi_card(
            "Opt-Out Contacts",
            metrics["total_opt_outs"],
            "Blocked before every send",
            tone="error" if metrics["total_opt_outs"] > 0 else "neutral",
            show_bar=metrics["total_opt_outs"] > 0,
        )

    # Quick navigation actions
    section_heading(
        "Quick Actions",
        "Jump directly into the next step of your messaging workflow.",
    )
    qa1, qa2, qa3, qa4, qa5 = st.columns(5)
    with qa1:
        if st.button("Connect WhatsApp", use_container_width=True, type="primary" if not (meta_ok or pw_saved) else "secondary"):
            navigate_to("WhatsApp Connection")
    with qa2:
        if st.button("Upload Contacts", use_container_width=True):
            navigate_to("Contacts")
    with qa3:
        if st.button("Compose Message", use_container_width=True, type="primary" if st.session_state.get("excel_report") is not None else "secondary"):
            navigate_to("Message Composer")
    with qa4:
        if st.button("Estimate Cost", use_container_width=True):
            navigate_to("Cost Calculator")
    with qa5:
        if st.button("View Reports", use_container_width=True):
            navigate_to("Campaign History")

    # Dual-Mode Connection Snapshot
    section_heading(
        "Dual-Mode Readiness",
        "Modes remain independently configured and never switch automatically.",
    )
    mc1, mc2 = st.columns(2)
    with mc1:
        mode_card(
            "Meta Cloud API — Official API",
            "Recommended compliant path with approved templates, quality pacing, and verified webhook delivery receipts.",
            badge_label="Validated" if meta_ok else "Not Validated",
            badge_tone="success" if meta_ok else "error",
            is_active=(active_mode == SendingMode.META_API.value),
            bullets=[
                "Requires Access Token, Phone Number ID & WABA ID",
                "Enforces 24-hour window & approved templates",
                "Supports HMAC-verified delivery & read updates",
            ],
        )
    with mc2:
        mode_card(
            "Playwright — Browser Automation",
            "Unofficial local Chromium automation for explicitly consenting test recipients without Meta API credentials.",
            badge_label="Connected" if pw_connected else ("Session Saved" if pw_saved else "Disconnected"),
            badge_tone="success" if pw_connected else ("warning" if pw_saved else "error"),
            is_active=(active_mode == SendingMode.PLAYWRIGHT_WEB.value),
            bullets=[
                "Works independently with QR code login",
                "Zero Meta API fees (infra & risk still apply)",
                "Verifies live outgoing bubble & status indicators",
            ],
        )

    # Verified message status breakdown
    section_heading(
        "Message Status Breakdown",
        "Verified evidence only — delivery and read counts stay 0 without verified Meta webhook events.",
    )
    status_items = [
        ("Sending", metrics.get("status_sending", 0), "info"),
        ("Submitted", metrics["status_submitted"], "info"),
        ("Sent", metrics["status_sent"], "info"),
        ("Delivered", metrics["status_delivered"], "success"),
        ("Read", metrics["status_read"], "accent"),
        ("Failed", metrics["status_failed"], "error"),
        ("Skipped", metrics["status_skipped"], "warning"),
        ("Unverified", metrics["status_unverified"], "warning"),
    ]
    r1_cols = st.columns(4)
    for col, (lbl, val, tone) in zip(r1_cols, status_items[:4]):
        with col:
            kpi_card(lbl, val, tone=tone, compact=True)
    r2_cols = st.columns(4)
    for col, (lbl, val, tone) in zip(r2_cols, status_items[4:]):
        with col:
            kpi_card(lbl, val, tone=tone, compact=True)

    # Recent campaigns
    section_heading(
        "Recent Campaign Activity",
        "Latest persisted campaigns from your local SQLite database.",
    )
    campaigns = repo.list_campaigns()[:10]
    if not campaigns:
        empty_state(
            "No campaigns executed yet",
            "Connect a sending mode, upload and validate an Excel contact list, preview your message, and confirm a campaign to see live records here.",
            icon="history",
        )
    else:
        rows = [
            {
                "Campaign ID": c.campaign_uid,
                "Name": c.name,
                "Mode": "Meta API" if c.sending_mode == "meta_api" else "Playwright Web",
                "Category": (c.message_category or "—").title(),
                "Eligible": c.eligible_count,
                "Est. Cost (₹)": f"{c.estimated_cost_inr:,.2f}",
                "Status": c.status.title(),
                "Created (UTC)": c.created_at.strftime("%Y-%m-%d %H:%M") if c.created_at else "",
            }
            for c in campaigns
        ]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
