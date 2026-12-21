"""Opt-Out Management page: add, inspect, and remove suppressed recipient numbers."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config.settings import AppSettings
from src.contacts.opt_out import OptOutService
from src.dashboard.components import empty_state, info_banner, page_header, section_heading
from src.db.repository import Repository


def render(app_settings: AppSettings, repo: Repository) -> None:
    opt_outs = repo.list_opt_outs()
    page_header(
        "Opt-Out Management",
        "Maintain the global suppression list. Opted-out numbers are automatically excluded before every send in both modes.",
        eyebrow="Compliance & Suppression",
        badge_label=f"{len(opt_outs)} suppressed",
        badge_tone="error" if opt_outs else "success",
    )

    svc = OptOutService(repo, default_region=app_settings.default_country_code)

    info_banner(
        "Adding a number here immediately sets its opt-in status to false and blocks it from future campaigns in both Meta API and Playwright modes.",
        title="Global Enforcement",
    )

    section_heading("Add Suppression Entry")
    with st.form("add_opt_out_form"):
        c1, c2 = st.columns(2)
        with c1:
            raw_num = st.text_input("Phone Number to Opt Out", placeholder="+919876543210")
        with c2:
            reason = st.text_input("Reason / Request Source", placeholder="Customer replied STOP")
        add_clicked = st.form_submit_button("Add to Opt-Out List", type="primary")

    if add_clicked:
        try:
            e164 = svc.add(raw_num, reason=reason, source="manual")
            st.success(f"Added {e164} to the opt-out suppression list.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not add opt-out: {exc}")

    section_heading("Active Suppression List", "All entries normalized to E.164 international format.")
    if not opt_outs:
        empty_state(
            "Opt-out list is empty",
            "Recipients who revoke consent or reply STOP can be added above and will be blocked automatically before every campaign send.",
            icon="shield",
        )
        return

    df = pd.DataFrame(
        [
            {
                "WhatsApp Number (E.164)": o.whatsapp_number_e164,
                "Reason": o.reason or "—",
                "Source": o.source,
                "Opted Out At (UTC)": o.opted_out_at.strftime("%Y-%m-%d %H:%M") if o.opted_out_at else "",
            }
            for o in opt_outs
        ]
    )
    st.dataframe(df, width="stretch", hide_index=True)

    r1, r2 = st.columns([3, 1])
    with r1:
        rem_num = st.selectbox(
            "Remove number from opt-out list (only if recipient re-consents)",
            options=[o.whatsapp_number_e164 for o in opt_outs],
        )
    with r2:
        st.markdown("<div style='height:1.75rem;'></div>", unsafe_allow_html=True)
        if st.button("Remove from Opt-Out List", use_container_width=True):
            svc.remove(rem_num)
            st.warning(f"Removed {rem_num}. Opt-in remains false until explicitly re-verified.")
            st.rerun()
