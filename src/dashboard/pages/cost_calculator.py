"""Cost Calculator page: Meta India pricing, volume tiers, taxes, BSP fees, 100/1k/10k matrix, Playwright info."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.config.settings import AppSettings, load_default_pricing
from src.core.models import MessageCategory, PricingConfig, SendingMode
from src.dashboard.components import (
    info_banner,
    kpi_card,
    kv_card,
    page_header,
    section_heading,
    workflow_stepper,
)
from src.db.repository import Repository
from src.messaging.cost_estimator import build_comparison_table, estimate_cost


def render(app_settings: AppSettings, repo: Repository) -> None:
    pricing: PricingConfig = st.session_state["pricing_config"]

    page_header(
        "Cost Calculator",
        "Official Meta WhatsApp Cloud API pricing estimator for India (+91) vs Playwright browser automation.",
        eyebrow="Pricing & Budgeting",
        badge_label=f"Rate Card: {pricing.effective_date}",
        badge_tone="info",
    )

    workflow_stepper(5)

    info_banner(
        f"Source: {pricing.source_url}  ·  Effective: {pricing.effective_date}  ·  "
        f"Verified: {pricing.verified_date}  ·  Currency: {pricing.currency} ({pricing.currency_symbol})",
        title="Verified Official Rate Card Metadata",
    )

    tab_calc, tab_matrix, tab_update = st.tabs(
        ["Estimate Campaign Cost", "100 / 1,000 / 10,000 Comparison", "Configure Pricing Rates"]
    )

    with tab_calc:
        section_heading("Campaign Cost Inputs", "Adjust sending mode, recipient volume, category, taxes, and allowances.")
        c1, c2, c3 = st.columns(3)
        with c1:
            mode_val = st.selectbox(
                "Sending Mode",
                options=[SendingMode.META_API.value, SendingMode.PLAYWRIGHT_WEB.value],
                format_func=lambda v: (
                    "Mode A: Playwright WhatsApp Web (Default)"
                    if v == SendingMode.PLAYWRIGHT_WEB.value
                    else "Mode B: Official Meta Cloud API (Optional)"
                ),
            )
            mode = SendingMode(mode_val)
        with c2:
            recipient_count = st.number_input(
                "Eligible Recipient Count", min_value=0, max_value=1_000_000, value=1000, step=100
            )
        with c3:
            category_val = st.selectbox(
                "Message Category (Meta Mode)",
                options=["marketing", "utility", "authentication", "service"],
                disabled=(mode == SendingMode.PLAYWRIGHT_WEB),
            )
            category = MessageCategory(category_val)

        c4, c5, c6 = st.columns(3)
        with c4:
            include_gst = st.checkbox(
                "Include GST", value=True, disabled=(mode == SendingMode.PLAYWRIGHT_WEB)
            )
        with c5:
            include_platform_fee = st.checkbox(
                "Include Monthly BSP Platform Fee",
                value=False,
                disabled=(mode == SendingMode.PLAYWRIGHT_WEB),
            )
        with c6:
            fep_count = st.number_input(
                "Free Entry Point Recipients",
                min_value=0,
                max_value=int(recipient_count),
                value=0,
                disabled=(mode == SendingMode.PLAYWRIGHT_WEB),
                help="Recipients messaging inside an active Click-to-WhatsApp Ad Free Entry Point window.",
            )

        est = estimate_cost(
            mode=mode,
            recipient_count=int(recipient_count),
            config=pricing,
            category=category,
            include_gst=include_gst,
            include_monthly_platform_fee=include_platform_fee,
            free_entry_point_count=int(fep_count),
        )

        section_heading("Estimated Breakdown")
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            kpi_card(
                "Billable Messages",
                est.billable_count,
                f"{est.free_allowance_applied} free allowance applied",
                tone="info",
                show_bar=True,
            )
        with m2:
            kpi_card(
                "Meta Subtotal",
                f"₹{est.meta_subtotal_inr:,.2f}",
                f"₹{est.unit_meta_rate_inr:.4f} / msg",
                tone="neutral",
            )
        with m3:
            kpi_card(
                "GST",
                f"₹{est.gst_amount_inr:,.2f}",
                f"{est.gst_rate * 100:.0f}% tax rate",
                tone="warning" if est.gst_amount_inr > 0 else "neutral",
            )
        with m4:
            kpi_card(
                "Total Estimated",
                f"₹{est.total_estimated_inr:,.2f}",
                "INR",
                tone="accent",
                show_bar=True,
            )

        if mode == SendingMode.PLAYWRIGHT_WEB:
            info_banner(
                "Zero Meta API messaging charges apply in Playwright WhatsApp Web mode. "
                "Internet connectivity, local/cloud infrastructure, maintenance time, and account-restriction risks still apply.",
                title="Playwright Cost Note",
            )
        else:
            st.caption(est.notes)
            if est.bsp_markup_total_inr > 0 or est.bsp_platform_fee_inr > 0:
                kv_card(
                    [
                        ("BSP Per-Message Markup", f"₹{est.bsp_markup_total_inr:,.2f}"),
                        ("Monthly BSP Platform Fee", f"₹{est.bsp_platform_fee_inr:,.2f}"),
                    ]
                )

    with tab_matrix:
        section_heading(
            "Marketing vs Utility Cost Comparison (India, INR)",
            "Standard side-by-side scaling table for 100, 1,000, and 10,000 delivered messages.",
        )
        mat_gst = st.checkbox("Include 18% GST in comparison table", value=True, key="matrix_gst")
        rows = build_comparison_table(pricing, include_gst=mat_gst)
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        section_heading("Playwright Browser Automation (100 / 1,000 / 10,000)")
        pw_rows = [
            {
                "Recipients": v,
                "Meta API Charge (₹)": "0.00",
                "Other Real Costs": "Internet, machine/cloud hosting, engineering maintenance, unofficial-automation risk",
            }
            for v in (100, 1000, 10000)
        ]
        st.dataframe(pd.DataFrame(pw_rows), width="stretch", hide_index=True)

    with tab_update:
        section_heading(
            "Configure Pricing Rates",
            "Update rates only from official Meta rate cards or your BSP contract. Changes persist locally in SQLite.",
        )
        with st.form("pricing_update_form"):
            p1, p2 = st.columns(2)
            with p1:
                mkt = st.number_input("Marketing Rate (₹/msg)", value=float(pricing.marketing_rate), format="%.4f", min_value=0.0)
                util = st.number_input("Utility Rate (₹/msg)", value=float(pricing.utility_rate), format="%.4f", min_value=0.0)
                auth = st.number_input("Authentication Rate (₹/msg)", value=float(pricing.authentication_rate), format="%.4f", min_value=0.0)
                svc_rate = st.number_input("Service Rate (₹/msg)", value=float(pricing.service_rate), format="%.4f", min_value=0.0)
            with p2:
                free_svc = st.number_input("Free Service Messages / Month / Number", value=int(pricing.free_service_messages_per_month), min_value=0)
                gst = st.number_input("GST Rate (decimal, e.g. 0.18)", value=float(pricing.gst_rate), format="%.4f", min_value=0.0, max_value=1.0)
                bsp_markup = st.number_input("BSP Markup (₹/msg)", value=float(pricing.bsp_markup_per_message), format="%.4f", min_value=0.0)
                bsp_fee = st.number_input("BSP Monthly Platform Fee (₹)", value=float(pricing.bsp_monthly_platform_fee), format="%.2f", min_value=0.0)
            eff_date = st.text_input("Effective Date (YYYY-MM-DD)", value=pricing.effective_date)
            src_url = st.text_input("Official Source URL", value=pricing.source_url)
            submitted = st.form_submit_button("Save Updated Pricing", type="primary")

        if submitted:
            updated = pricing.model_copy(
                update={
                    "marketing_rate": mkt,
                    "utility_rate": util,
                    "authentication_rate": auth,
                    "service_rate": svc_rate,
                    "free_service_messages_per_month": int(free_svc),
                    "gst_rate": gst,
                    "bsp_markup_per_message": bsp_markup,
                    "bsp_monthly_platform_fee": bsp_fee,
                    "effective_date": eff_date.strip(),
                    "source_url": src_url.strip(),
                }
            )
            st.session_state["pricing_config"] = updated
            repo.set_setting("pricing_config", updated.model_dump())
            st.success("Pricing configuration saved.")

        if st.button("Reset to Verified Defaults (src/config/pricing_defaults.json)"):
            defaults = load_default_pricing()
            st.session_state["pricing_config"] = defaults
            repo.set_setting("pricing_config", defaults.model_dump())
            st.info("Pricing reset to defaults.")
            st.rerun()
