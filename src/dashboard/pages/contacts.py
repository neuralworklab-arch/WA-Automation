"""Contacts page: Excel upload, dynamic columns, validation reports, manual entry, opt-in management."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from src.config.settings import AppSettings
from src.contacts.excel_processor import read_excel_contacts
from src.contacts.validator import validate_contact_rows, validate_phone_number
from src.core.models import ContactRecord
from src.dashboard.components import (
    empty_state,
    info_banner,
    kpi_card,
    navigate_to,
    page_header,
    placeholder_chips,
    section_heading,
    workflow_stepper,
)
from src.db.repository import Repository


def render(app_settings: AppSettings, repo: Repository) -> None:
    report = st.session_state.get("excel_report")
    page_header(
        "Contacts",
        "Upload Excel (.xlsx) contact lists with dynamic columns, validate phone numbers, manage opt-in status, and inspect issues.",
        eyebrow="Audience & Validation",
        badge_label=f"{report.eligible_count} eligible loaded" if report is not None else "No file loaded",
        badge_tone="success" if (report is not None and report.eligible_count > 0) else "neutral",
    )

    workflow_stepper(2 if report is not None else 1)

    tab_upload, tab_manual, tab_saved = st.tabs(
        ["Excel Upload & Validation", "Manual Contact Entry", "Saved Contacts DB"]
    )

    with tab_upload:
        info_banner(
            "Required columns: name, whatsapp_number. Optional columns (amount, due_date, city, customer_id, product_name, opt_in) are detected dynamically. Phone numbers are strictly preserved as strings.",
            title="Excel Schema & String Safety",
        )
        col_f, col_r = st.columns([2, 1])
        with col_f:
            uploaded = st.file_uploader("Upload Excel (.xlsx) file", type=["xlsx"])
        with col_r:
            default_region = st.text_input(
                "Default Country Code (ISO)", value=app_settings.default_country_code, max_chars=2
            ).upper()
            assume_opt_in = st.checkbox(
                "Confirm uploaded rows have opted in (only when file has no opt_in column)",
                value=False,
            )

        if uploaded is not None:
            try:
                content = uploaded.getvalue()
                with st.spinner("Reading Excel workbook and validating phone numbers..."):
                    headers, extra_cols, rows = read_excel_contacts(uploaded.name, content)
                    opt_outs = repo.get_opt_out_set()
                    report = validate_contact_rows(
                        filename=uploaded.name,
                        headers=headers,
                        extra_columns=extra_cols,
                        rows=rows,
                        default_region=default_region or "IN",
                        opt_out_numbers=opt_outs,
                        assume_opt_in_if_column_missing=assume_opt_in,
                    )
                st.session_state["excel_report"] = report
            except Exception as exc:
                st.error(f"Excel validation failed: {exc}")

        report = st.session_state.get("excel_report")
        if report is None:
            empty_state(
                "No Excel file validated yet",
                "Upload an .xlsx spreadsheet above (or sample_data/sample_contacts.xlsx) to inspect detected headers, E.164 normalization, duplicates, and opt-out exclusions.",
                icon="users",
            )
        else:
            section_heading(
                f"Validation Report — {report.filename}",
                f"Detected {len(report.headers)} columns ({len(report.extra_columns)} dynamic extra).",
            )
            placeholder_chips(report.headers)

            m1, m2, m3, m4, m5 = st.columns(5)
            with m1:
                kpi_card("Total Rows", report.total_rows, compact=True)
            with m2:
                kpi_card("Valid Unique", len(report.valid_contacts), tone="success", compact=True, show_bar=True)
            with m3:
                kpi_card("Invalid", len(report.invalid_contacts), tone="error" if report.invalid_contacts else "neutral", compact=True)
            with m4:
                kpi_card("Duplicates", len(report.duplicate_contacts), tone="warning" if report.duplicate_contacts else "neutral", compact=True)
            with m5:
                kpi_card("Opted Out", len(report.opted_out_contacts), tone="error" if report.opted_out_contacts else "neutral", compact=True)

            if report.valid_contacts:
                section_heading("Valid Contact Preview")
                preview_rows = [
                    {
                        "name": c.name,
                        "whatsapp_number": c.whatsapp_number_e164,
                        "country": c.country_code,
                        "opt_in": c.opt_in_status,
                        **{k: str(v) for k, v in c.extra_fields.items()},
                    }
                    for c in report.valid_contacts
                ]
                st.dataframe(pd.DataFrame(preview_rows), width="stretch", hide_index=True)

                b1, b2 = st.columns([2, 1])
                with b1:
                    if st.button("Save Valid Contacts to Local Database", type="primary", use_container_width=True):
                        saved_count = 0
                        for c in report.valid_contacts:
                            repo.upsert_contact(c)
                            saved_count += 1
                        st.success(f"Saved/updated {saved_count} valid contact(s) in SQLite.")
                with b2:
                    if st.button("Proceed to Compose Message →", use_container_width=True):
                        navigate_to("Message Composer")

            if report.invalid_contacts:
                with st.expander(f"Invalid Rows ({len(report.invalid_contacts)})", expanded=True):
                    inv_rows = [
                        {
                            "name": c.name,
                            "raw_number": c.whatsapp_number_raw,
                            "issues": "; ".join(c.issues),
                        }
                        for c in report.invalid_contacts
                    ]
                    st.dataframe(pd.DataFrame(inv_rows), width="stretch", hide_index=True)

            if report.duplicate_contacts:
                with st.expander(f"Duplicate Rows ({len(report.duplicate_contacts)})"):
                    dup_rows = [
                        {
                            "name": c.name,
                            "number": c.whatsapp_number_e164 or c.whatsapp_number_raw,
                            "reason": "; ".join(c.issues),
                        }
                        for c in report.duplicate_contacts
                    ]
                    st.dataframe(pd.DataFrame(dup_rows), width="stretch", hide_index=True)

            if report.opted_out_contacts:
                with st.expander(f"Opted-Out Rows — Automatically Excluded ({len(report.opted_out_contacts)})"):
                    oo_rows = [
                        {
                            "name": c.name,
                            "number": c.whatsapp_number_e164,
                            "reason": "; ".join(c.issues),
                        }
                        for c in report.opted_out_contacts
                    ]
                    st.dataframe(pd.DataFrame(oo_rows), width="stretch", hide_index=True)

            if report.empty_value_warnings:
                with st.expander(f"Empty Value Warnings ({len(report.empty_value_warnings)})"):
                    st.dataframe(
                        pd.DataFrame(report.empty_value_warnings),
                        width="stretch",
                        hide_index=True,
                    )

    with tab_manual:
        section_heading("Add Individual Contact", "Validate a single phone number and persist it with explicit opt-in metadata.")
        with st.form("manual_contact_form"):
            c1, c2 = st.columns(2)
            with c1:
                name = st.text_input("Full Name *", placeholder="e.g., Aarav Sharma")
                raw_phone = st.text_input("WhatsApp Number (string, e.g. +919876543210) *", placeholder="+919876543210")
                region = st.text_input("Default Region (if no + prefix)", value="IN", max_chars=2)
            with c2:
                opt_in = st.checkbox("Recipient has explicitly opted in", value=False)
                opt_in_source = st.text_input("Opt-In Source / Evidence", value="manual_consent")
                extra_json = st.text_area(
                    "Extra Fields (optional JSON)",
                    value='{"amount": "1500", "due_date": "2026-12-31", "city": "Mumbai"}',
                    height=95,
                )
            submitted = st.form_submit_button("Validate & Save Contact", type="primary")

        if submitted:
            ok, e164, country_code, err = validate_phone_number(
                raw_phone, default_region=region.upper() or "IN"
            )
            if not name.strip():
                st.error("Name is required.")
            elif not ok or not e164:
                st.error(err or "Invalid phone number.")
            else:
                try:
                    extra = json.loads(extra_json) if extra_json.strip() else {}
                    if not isinstance(extra, dict):
                        raise ValueError("Extra fields JSON must be an object.")
                except ValueError as exc:
                    st.error(f"Invalid extra fields JSON: {exc}")
                    extra = None
                if extra is not None:
                    opt_outs = repo.get_opt_out_set()
                    contact = ContactRecord(
                        name=name.strip(),
                        whatsapp_number_raw=raw_phone.strip(),
                        whatsapp_number_e164=e164,
                        country_code=country_code,
                        opt_in_status=opt_in and (e164 not in opt_outs),
                        opt_in_source=opt_in_source.strip() if opt_in else None,
                        extra_fields=extra,
                    )
                    repo.upsert_contact(contact)
                    if e164 in opt_outs:
                        st.warning(f"Saved {e164}, but recipient is currently on the opt-out list.")
                    else:
                        st.success(f"Saved contact {contact.name} ({e164}).")

    with tab_saved:
        saved = repo.list_contacts()
        if not saved:
            empty_state(
                "No contacts saved in database",
                "Validate an Excel sheet and click 'Save Valid Contacts to Local Database', or add a contact manually.",
                icon="users",
            )
        else:
            section_heading(f"Saved Contacts ({len(saved)})", "Persisted locally in SQLite.")
            df = pd.DataFrame(
                [
                    {
                        "Name": c.name,
                        "WhatsApp (E.164)": c.whatsapp_number_e164,
                        "Country": c.country_code or "",
                        "Opt-In": c.opt_in_status,
                        "Opt-In Source": c.opt_in_source or "",
                        "Extra Fields": c.extra_fields_json,
                    }
                    for c in saved
                ]
            )
            st.dataframe(df, width="stretch", hide_index=True)
            d1, d2 = st.columns([3, 1])
            with d1:
                del_num = st.selectbox(
                    "Select contact to delete", options=[c.whatsapp_number_e164 for c in saved]
                )
            with d2:
                st.markdown("<div style='height:1.75rem;'></div>", unsafe_allow_html=True)
                if st.button("Delete Selected Contact", use_container_width=True):
                    repo.delete_contact(del_num)
                    st.success(f"Deleted {del_num}.")
                    st.rerun()
