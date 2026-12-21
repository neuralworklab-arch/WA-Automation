"""Campaign History page: persistent message log, status evidence, filters, CSV/Excel exports."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.campaigns.reporter import export_messages_to_csv_bytes, export_messages_to_excel_bytes
from src.config.settings import AppSettings
from src.dashboard.components import (
    empty_state,
    kpi_card,
    page_header,
    section_heading,
    workflow_stepper,
)
from src.db.repository import Repository


def render(app_settings: AppSettings, repo: Repository) -> None:
    campaigns = repo.list_campaigns()
    page_header(
        "Campaign History",
        "Inspect persistent message logs, verified webhook status evidence, failure reasons, and download Excel/CSV reports.",
        eyebrow="Audit & Reports",
        badge_label=f"{len(campaigns)} campaigns",
        badge_tone="info" if campaigns else "neutral",
    )

    workflow_stepper(7)

    campaign_filter_options = ["All Campaigns"] + [
        f"{c.campaign_uid} — {c.name}" for c in campaigns
    ]
    selected = st.selectbox("Filter by Campaign", options=campaign_filter_options)
    selected_uid = None if selected == "All Campaigns" else selected.split(" — ", 1)[0]

    records = repo.list_messages(campaign_uid=selected_uid)
    if not records:
        empty_state(
            "No message records found yet",
            "After you confirm and execute a campaign, every recipient attempt — including status, evidence, provider ID, and failure reason — appears here with CSV and Excel exports.",
            icon="history",
        )
        return

    all_statuses = sorted({r.status for r in records})
    status_filter = st.multiselect(
        "Filter by Status",
        options=all_statuses,
        default=all_statuses,
    )
    filtered = [r for r in records if r.status in status_filter]

    # Quick summary KPIs for filtered selection
    sending_cnt = sum(1 for r in filtered if r.status == "sending")
    submitted_cnt = sum(1 for r in filtered if r.status in ("submitted", "sent"))
    delivered_cnt = sum(1 for r in filtered if r.status in ("delivered", "read"))
    failed_cnt = sum(1 for r in filtered if r.status == "failed")
    skipped_cnt = sum(1 for r in filtered if r.status in ("skipped", "unverified"))

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        kpi_card("Matching Records", len(filtered), compact=True)
    with k2:
        kpi_card("Sending", sending_cnt, tone="info", compact=True)
    with k3:
        kpi_card("Submitted / Sent", submitted_cnt, tone="info", compact=True)
    with k4:
        kpi_card("Delivered / Read", delivered_cnt, tone="success", compact=True)
    with k5:
        kpi_card("Failed / Skipped", failed_cnt + skipped_cnt, tone="error" if failed_cnt else "warning", compact=True)

    section_heading(
        "Message Records",
        "Delivery and read statuses appear strictly when verified Meta webhook evidence is recorded.",
    )
    rows = [
        {
            "Campaign ID": r.campaign_uid,
            "Recipient": r.recipient_name,
            "Number": r.recipient_number_e164,
            "Mode": r.sending_mode,
            "Status": r.status,
            "Evidence": r.status_evidence or "",
            "Provider Msg ID": r.provider_message_id or "—",
            "Failure Reason": r.failure_reason or "",
            "Message": r.personalized_message,
            "Timestamp (UTC)": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else "",
        }
        for r in filtered
    ]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    st.caption(
        "Statuses distinguish submitted, sent, delivered, read, failed, skipped, and unverified."
    )

    section_heading("Download Reports", "Export filtered records safely with spreadsheet formula-injection protection.")
    col_csv, col_xlsx = st.columns(2)
    with col_csv:
        st.download_button(
            "Download CSV Report",
            data=export_messages_to_csv_bytes(filtered),
            file_name=f"campaign_history_{selected_uid or 'all'}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col_xlsx:
        st.download_button(
            "Download Excel (.xlsx) Report",
            data=export_messages_to_excel_bytes(filtered),
            file_name=f"campaign_history_{selected_uid or 'all'}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
