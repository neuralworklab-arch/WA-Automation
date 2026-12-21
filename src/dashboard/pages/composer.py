"""Message Composer page: dynamic personalization, link validation, Meta mapping, pre-send confirmation, real send."""

from __future__ import annotations

import json
import re

import pandas as pd
import streamlit as st

from src.campaigns.manager import CampaignManager
from src.config.settings import AppSettings
from src.core.models import MessageCategory, PricingConfig, SendingMode
from src.dashboard.components import (
    _render_html,
    empty_state,
    info_banner,
    kpi_card,
    kv_card,
    navigate_to,
    page_header,
    placeholder_chips,
    section_heading,
    warning_banner,
    whatsapp_preview,
    workflow_stepper,
)
from src.db.repository import Repository
from src.messaging.links import validate_whatsapp_link
from src.messaging.personalization import detect_unknown_placeholders, personalize_message
from src.messaging.templates import TemplateService


def render(app_settings: AppSettings, repo: Repository) -> None:
    active_mode = SendingMode(st.session_state.get("active_mode", SendingMode.PLAYWRIGHT_WEB.value))
    meta_ok = bool(st.session_state.get("meta_validated"))
    pw_sender = st.session_state["playwright_sender"]
    pw_status = pw_sender.validate_connection() if active_mode == SendingMode.PLAYWRIGHT_WEB else None
    pw_connected = bool(pw_status and pw_status.connected)

    page_header(
        "Message Composer",
        "Compose personalized messages, validate links and placeholders, preview output, review cost, and confirm real submission.",
        eyebrow="Campaign Builder",
        badge_label=(
            "Meta Cloud API"
            if active_mode == SendingMode.META_API
            else ("Playwright · Connected" if pw_connected else "Playwright · Disconnected")
        ),
        badge_tone=(
            "success"
            if ((active_mode == SendingMode.META_API and meta_ok) or (active_mode == SendingMode.PLAYWRIGHT_WEB and pw_connected))
            else "error"
        ),
    )

    report = st.session_state.get("excel_report")
    if active_mode == SendingMode.META_API and not meta_ok:
        warning_banner(
            "Please connect your Meta WhatsApp Cloud API in Settings before starting a campaign.",
            title="Meta API Credentials Required",
        )

    if report is None:
        workflow_stepper(1)
        empty_state(
            "Upload contacts before composing",
            "Upload and validate an Excel (.xlsx) contact sheet in the Contacts section to unlock dynamic placeholders, previews, and pre-send confirmation.",
            icon="users",
        )
        col_sp1, col_btn, col_sp2 = st.columns([2, 1, 2])
        with col_btn:
            if st.button("Go to Contacts →", type="primary", use_container_width=True):
                navigate_to("Contacts")
        return

    workflow_stepper(4)

    pricing: PricingConfig = st.session_state["pricing_config"]
    tpl_svc = TemplateService(repo)

    if active_mode == SendingMode.PLAYWRIGHT_WEB:
        warning_banner(
            "Mode A (Playwright WhatsApp Web) is active. This is unofficial browser automation — "
            "only submit messages to explicitly consenting test recipients.",
            title="Unofficial Automation Mode",
        )

    col_name, col_hdrs = st.columns([1, 2])
    with col_name:
        campaign_name = st.text_input("Campaign Name", value="Payment Reminder Campaign")
    with col_hdrs:
        st.caption("Available Excel Column Placeholders (insert inside curly braces)")
        placeholder_chips(report.headers)

    meta_template_name = None
    meta_language = "en"
    meta_param_mapping: list[str] = []
    meta_button_url_param = None
    selected_category = MessageCategory.UTILITY

    if active_mode == SendingMode.META_API:
        meta_tpls = tpl_svc.list_templates(source="meta")
        category_str = st.selectbox(
            "Message Category",
            options=["utility", "marketing", "authentication", "service"],
            index=0,
        )
        selected_category = MessageCategory(category_str)

        if meta_tpls:
            tpl_choice = st.selectbox(
                "Select Approved Meta Template",
                options=["(Free-form — only allowed inside open 24h customer service window)"]
                + [f"{t.meta_template_name} ({t.meta_language})" for t in meta_tpls],
            )
            if not tpl_choice.startswith("(Free-form"):
                chosen_tpl = next(
                    t for t in meta_tpls if f"{t.meta_template_name} ({t.meta_language})" == tpl_choice
                )
                meta_template_name = chosen_tpl.meta_template_name
                meta_language = chosen_tpl.meta_language or "en"
                selected_category = MessageCategory(chosen_tpl.category.lower())
                template_body = chosen_tpl.body
                whatsapp_preview(
                    template_body,
                    recipient_name=chosen_tpl.meta_template_name or "Approved Template",
                    recipient_number=f"{chosen_tpl.meta_language} · {chosen_tpl.category.upper()}",
                    tag="APPROVED",
                    footer_note="Locked Meta template text",
                )
                var_nums = sorted({int(m) for m in re.findall(r"\{\{(\d+)\}\}", template_body)})
                if var_nums:
                    section_heading("Map Excel Columns to Approved Meta Variables")
                    map_cols = st.columns(min(3, len(var_nums)))
                    for i, vn in enumerate(var_nums):
                        with map_cols[i % len(map_cols)]:
                            col_sel = st.selectbox(
                                f"Meta variable {{{{{vn}}}}}",
                                options=report.headers,
                                key=f"meta_var_{vn}",
                            )
                            meta_param_mapping.append(col_sel)
                meta_button_url_param = (
                    st.text_input(
                        "Optional Dynamic URL Button Suffix (only if template defines a dynamic URL button)",
                        value="",
                    ).strip()
                    or None
                )
            else:
                template_body = st.text_area(
                    "Message Body (Service Window Only)",
                    value="Hello {name}, your pending amount is Rs. {amount}. Please complete your payment before {due_date}.",
                    height=135,
                )
        else:
            info_banner(
                "No approved Meta templates synced yet. Sync templates in WhatsApp Connection "
                "or compose a message restricted to recipients with an open 24-hour customer service window.",
                title="No Synced Templates",
            )
            template_body = st.text_area(
                "Message Body",
                value="Hello {name}, your pending amount is Rs. {amount}. Please complete your payment before {due_date}.",
                height=135,
            )
    else:
        local_tpls = tpl_svc.list_templates(source="local")
        default_body = "Hello {name}, your pending amount is Rs. {amount}. Please complete your payment before {due_date}."
        if local_tpls:
            load_choice = st.selectbox(
                "Load Saved Template (optional)",
                options=["(Write custom message)"] + [t.name for t in local_tpls],
            )
            if load_choice != "(Write custom message)":
                t = next(x for x in local_tpls if x.name == load_choice)
                default_body = t.body
        template_body = st.text_area("Message Body", value=default_body, height=135)

    col_link, col_def = st.columns(2)
    with col_link:
        link_url = st.text_input(
            "Optional WhatsApp Group or Channel Invite Link",
            placeholder="https://chat.whatsapp.com/... or https://whatsapp.com/channel/...",
        )
        if link_url.strip():
            lres = validate_whatsapp_link(link_url)
            if lres.is_valid_format:
                st.success(f"{lres.reason} ({lres.link_type.upper()})")
                st.caption(lres.active_status_note)
            else:
                st.error(lres.reason)
            if active_mode == SendingMode.META_API and meta_template_name:
                st.caption(
                    "Meta template mode enforces approved template text and button restrictions; "
                    "extra links are NOT injected outside approved template components."
                )
    with col_def:
        defaults_raw = st.text_input(
            "Default Values for Missing Placeholders (JSON)",
            value="{}",
            help='Example: {"city": "your city", "amount": "0"}',
        )
        skip_incomplete = st.checkbox("Skip rows with missing values or unknown placeholders", value=True)
        include_gst = st.checkbox("Include 18% GST in cost estimate", value=True)

    try:
        default_values = json.loads(defaults_raw) if defaults_raw.strip() else {}
        if not isinstance(default_values, dict):
            default_values = {}
    except ValueError:
        st.error("Default values must be valid JSON.")
        default_values = {}

    if not meta_template_name:
        unknown_phs = detect_unknown_placeholders(template_body, report.headers)
        if unknown_phs:
            st.error(f"Unknown placeholder(s) detected: {', '.join(unknown_phs)}")

    # Side-by-side WhatsApp Preview
    section_heading(
        "Personalized Message Preview",
        "Inspect exactly how the rendered message appears for a real validated contact before submitting.",
    )
    eligible_preview_pool = [c for c in report.valid_contacts if not c.is_duplicate]
    if eligible_preview_pool:
        preview_idx = st.selectbox(
            "Select contact to preview",
            options=list(range(min(10, len(eligible_preview_pool)))),
            format_func=lambda i: f"{eligible_preview_pool[i].name} ({eligible_preview_pool[i].whatsapp_number_e164})",
        )
        preview_contact = eligible_preview_pool[preview_idx]
        if meta_template_name:
            rendered_preview = template_body
            for i, col_name in enumerate(meta_param_mapping, start=1):
                val = preview_contact.extra_fields.get(col_name, "")
                if col_name == "name":
                    val = preview_contact.name
                elif col_name == "whatsapp_number":
                    val = preview_contact.whatsapp_number_e164 or ""
                rendered_preview = rendered_preview.replace(f"{{{{{i}}}}}", str(val))
            whatsapp_preview(
                rendered_preview,
                recipient_name=preview_contact.name,
                recipient_number=preview_contact.whatsapp_number_e164 or "",
                tag="META TEMPLATE",
                footer_note="Preview only · Not sent",
            )
        else:
            pres = personalize_message(
                template_body=template_body,
                contact=preview_contact,
                available_headers=report.headers,
                default_values=default_values,
                skip_incomplete=skip_incomplete,
                link_url=link_url or None,
            )
            whatsapp_preview(
                pres.rendered_text,
                recipient_name=preview_contact.name,
                recipient_number=preview_contact.whatsapp_number_e164 or "",
                tag="SKIPPED" if pres.skipped else "READY",
                footer_note="Draft preview · Not sent",
            )
            if pres.skipped:
                st.warning(f"This row would be SKIPPED: {pres.skip_reason}")
            elif pres.defaults_applied:
                st.caption(f"Defaults applied: {pres.defaults_applied}")

    st.divider()
    section_heading(
        "Pre-Send Confirmation Summary",
        "Review all recipient counts, consent status, links, and cost estimates before unlocking real sending.",
    )

    manager = CampaignManager(repo, pricing)
    summary = manager.build_pre_send_summary(
        sending_mode=active_mode,
        report=report,
        template_body=template_body,
        default_values=default_values,
        skip_incomplete=skip_incomplete,
        link_url=link_url or None,
        message_category=selected_category,
        include_gst=include_gst,
    )

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    with k1:
        kpi_card("Uploaded", summary.total_uploaded, compact=True)
    with k2:
        kpi_card("Valid", summary.valid_count, tone="info", compact=True)
    with k3:
        kpi_card("Invalid", summary.invalid_count, tone="error" if summary.invalid_count else "neutral", compact=True)
    with k4:
        kpi_card("Duplicates", summary.duplicate_count, tone="warning" if summary.duplicate_count else "neutral", compact=True)
    with k5:
        kpi_card("Opted Out", summary.opted_out_count, tone="error" if summary.opted_out_count else "neutral", compact=True)
    with k6:
        kpi_card("Eligible", summary.eligible_count, tone="accent", compact=True, show_bar=True)

    c_left, c_right = st.columns(2)
    with c_left:
        left_rows = [
            ("Selected Mode", "Meta Cloud API" if summary.sending_mode == SendingMode.META_API else "Playwright Web"),
            ("Consent Verification", "All eligible opted in" if summary.consent_verified else "Review missing opt-ins"),
        ]
        if summary.link_url:
            left_rows.append((f"Link ({summary.link_type or 'unverified'})", summary.link_url))
        kv_card(left_rows)
    with c_right:
        kv_card(
            [
                ("Estimated Total (INR)", f"₹{summary.estimated_cost.total_estimated_inr:,.2f}"),
                ("GST Included", f"₹{summary.estimated_cost.gst_amount_inr:,.2f}"),
                ("Billable Count", str(summary.estimated_cost.billable_count)),
            ]
        )
    st.caption(summary.estimated_cost.notes)

    for w in summary.warnings:
        warning_banner(w)

    if summary.sample_messages:
        with st.expander("View Sample Personalized Messages"):
            st.dataframe(pd.DataFrame(summary.sample_messages), width="stretch", hide_index=True)

    st.divider()
    section_heading("Explicit Confirmation Required", "Both verification checkboxes must be ticked before real sending unlocks.")
    consent_confirmed = st.checkbox(
        "I verify that all eligible recipients have explicitly consented (opted in) to receive this WhatsApp message.",
        value=False,
    )
    pre_send_confirmed = st.checkbox(
        "I have reviewed the mode, recipient counts, samples, link, and estimated cost, and confirm real message submission.",
        value=False,
    )

    sender = (
        st.session_state.get("meta_sender")
        if active_mode == SendingMode.META_API
        else pw_sender
    )
    connection_ready = (
        pw_connected if active_mode == SendingMode.PLAYWRIGHT_WEB else meta_ok
    )

    # Compact live connection indicator directly above Send Campaign button
    if connection_ready:
        indicator_msg = (
            "✓ WhatsApp Connected — Browser Control Active — Ready to Send"
            if active_mode == SendingMode.PLAYWRIGHT_WEB
            else "✓ Meta Cloud API Connected — Validated — Ready to Send"
        )
        _render_html(
            f'<div style="color:var(--wa-success);font-weight:650;font-size:0.88rem;'
            f'margin:0.4rem 0 0.65rem 0;">{indicator_msg}</div>'
        )
    else:
        indicator_msg = (
            "✗ WhatsApp Disconnected — Reconnection Required"
            if active_mode == SendingMode.PLAYWRIGHT_WEB
            else "Please connect your Meta WhatsApp Cloud API in Settings before starting a campaign."
        )
        _render_html(
            f'<div style="color:var(--wa-error);font-weight:650;font-size:0.88rem;'
            f'margin:0.4rem 0 0.65rem 0;">{indicator_msg}</div>'
        )

    can_send = (
        consent_confirmed
        and pre_send_confirmed
        and summary.eligible_count > 0
        and sender is not None
        and connection_ready
    )

    col_send, col_cancel = st.columns([2, 1])
    with col_cancel:
        if st.button("Cancel Active Send", use_container_width=True):
            if sender:
                sender.cancel()
            st.info("Cancellation signal sent to active sender.")

    with col_send:
        if st.button(
            "Send Campaign Now (Real Submission)",
            type="primary",
            disabled=not can_send,
            use_container_width=True,
        ):
            if hasattr(sender, "reset_cancel"):
                sender.reset_cancel()
            progress_bar = st.progress(0.0, text="Starting campaign...")

            def _on_progress(idx: int, total: int, masked_num: str) -> None:
                progress_bar.progress(idx / max(1, total), text=f"Processing {idx}/{total} ({masked_num})")

            try:
                outcome = manager.execute_campaign(
                    campaign_name=campaign_name,
                    sender=sender,
                    report=report,
                    template_body=template_body,
                    pre_send_confirmed=pre_send_confirmed,
                    consent_confirmed=consent_confirmed,
                    message_category=selected_category,
                    default_values=default_values,
                    skip_incomplete=skip_incomplete,
                    link_url=link_url or None,
                    meta_template_name=meta_template_name,
                    meta_language=meta_language,
                    meta_param_mapping=meta_param_mapping or None,
                    meta_button_url_param=meta_button_url_param,
                    include_gst=include_gst,
                    progress_callback=_on_progress,
                )
                progress_bar.progress(1.0, text="Campaign finished.")
                st.success(f"Campaign `{outcome['campaign_uid']}` completed.")
                st.json(outcome["counts"])
            except Exception as exc:
                st.error(f"Campaign halted: {exc}")
