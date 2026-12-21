"""Message Templates page: create, edit, delete local templates and view synced Meta templates."""

from __future__ import annotations

import json

import streamlit as st

from src.config.settings import AppSettings
from src.dashboard.components import (
    empty_state,
    page_header,
    placeholder_chips,
    section_heading,
    whatsapp_preview,
)
from src.db.repository import Repository
from src.messaging.personalization import extract_placeholders
from src.messaging.templates import TemplateService


def render(app_settings: AppSettings, repo: Repository) -> None:
    svc = TemplateService(repo)
    local_templates = svc.list_templates(source="local")
    meta_templates = svc.list_templates(source="meta")

    page_header(
        "Message Templates",
        "Create, edit, and delete reusable personalized templates or inspect approved templates synced from Meta.",
        eyebrow="Content Library",
        badge_label=f"{len(local_templates)} local · {len(meta_templates)} Meta",
        badge_tone="info",
    )

    report = st.session_state.get("excel_report")
    detected_headers = report.headers if report else ["name", "whatsapp_number", "amount", "due_date"]

    section_heading(
        "Available Dynamic Placeholders",
        "Derived from uploaded Excel headers (or default payment reminder columns when no file is loaded).",
    )
    placeholder_chips(detected_headers)

    tab_manage, tab_meta = st.tabs(["Local Templates (CRUD)", "Synced Meta Templates"])

    with tab_manage:
        edit_options = ["+ Create New Template"] + [t.name for t in local_templates]
        selected_name = st.selectbox("Select template to edit or create new", options=edit_options)

        editing = None
        if selected_name != "+ Create New Template":
            editing = next((t for t in local_templates if t.name == selected_name), None)

        col_editor, col_preview = st.columns([3, 2])
        with col_editor:
            with st.form("template_editor_form"):
                tpl_name = st.text_input(
                    "Template Name *",
                    value=editing.name if editing else "",
                    placeholder="e.g., Monthly Payment Reminder",
                )
                tpl_category = st.selectbox(
                    "Message Category",
                    options=["utility", "marketing", "authentication", "service"],
                    index=["utility", "marketing", "authentication", "service"].index(
                        editing.category
                        if editing and editing.category in ("utility", "marketing", "authentication", "service")
                        else "utility"
                    ),
                )
                tpl_body = st.text_area(
                    "Template Body *",
                    value=(
                        editing.body
                        if editing
                        else "Hello {name}, your pending amount is Rs. {amount}. Please complete your payment before {due_date}."
                    ),
                    height=150,
                )
                tpl_link = st.text_input(
                    "Optional WhatsApp Group or Channel Link",
                    value=editing.link_url or "" if editing else "",
                    placeholder="https://chat.whatsapp.com/... or https://whatsapp.com/channel/...",
                )
                tpl_defaults = st.text_input(
                    "Default Values for Missing Placeholders (JSON)",
                    value=editing.default_values_json if editing else "{}",
                )
                saved = st.form_submit_button("Save Template", type="primary")

            if saved:
                try:
                    defaults_dict = json.loads(tpl_defaults) if tpl_defaults.strip() else {}
                    if not isinstance(defaults_dict, dict):
                        raise ValueError("Defaults must be a JSON object.")
                    svc.save_local_template(
                        name=tpl_name,
                        body=tpl_body,
                        category=tpl_category,
                        default_values={str(k): str(v) for k, v in defaults_dict.items()},
                        link_url=tpl_link,
                    )
                    st.success(f"Saved template '{tpl_name}'.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not save template: {exc}")

        with col_preview:
            section_heading("Template Preview", "Saved template appearance as an outgoing WhatsApp message.")
            if editing:
                whatsapp_preview(
                    editing.body,
                    recipient_name=editing.name,
                    recipient_number=f"Category: {editing.category.upper()}",
                    tag="LOCAL",
                    footer_note="Template preview",
                )
                phs = extract_placeholders(editing.body)
                if phs:
                    st.caption("Detected placeholders:")
                    placeholder_chips(phs)
                if st.button("Delete Selected Template", use_container_width=True):
                    svc.delete_template(editing.id)
                    st.warning(f"Deleted template '{editing.name}'.")
                    st.rerun()
            else:
                whatsapp_preview(
                    "Hello {name}, your pending amount is Rs. {amount}. Please complete your payment before {due_date}.",
                    recipient_name="New Template",
                    recipient_number="Save to preview your custom body",
                    tag="DRAFT",
                    footer_note="Example preview",
                )

    with tab_meta:
        if not meta_templates:
            empty_state(
                "No approved Meta templates synced",
                "Validate your Meta Cloud API connection and click 'Sync Approved Templates' inside WhatsApp Connection.",
                icon="file",
            )
        else:
            for mt in meta_templates:
                with st.expander(
                    f"{mt.meta_template_name} ({mt.meta_language}) — {mt.category.upper()} [{mt.meta_status}]"
                ):
                    whatsapp_preview(
                        mt.body,
                        recipient_name=mt.meta_template_name or "Meta Template",
                        recipient_number=f"{mt.meta_language} · {mt.category.upper()}",
                        tag=mt.meta_status or "APPROVED",
                        footer_note="Meta approved template",
                    )
                    st.caption(
                        "Meta template rules apply: approved text and button restrictions cannot be altered during send."
                    )
