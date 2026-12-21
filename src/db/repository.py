"""Repository helpers for CRUD operations on contacts, opt-outs, templates, campaigns, and settings."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.core.models import ContactRecord, MessageStatus
from src.db.database import DatabaseManager
from src.db.models import (
    AppSettingORM,
    CampaignORM,
    ContactORM,
    MessageRecordORM,
    MessageTemplateORM,
    OptOutORM,
    WebhookEventORM,
)

# Status hierarchy used to prevent regressing a verified read/delivered status on out-of-order webhooks
_STATUS_RANK: dict[str, int] = {
    MessageStatus.SKIPPED.value: 0,
    MessageStatus.SENDING.value: 1,
    MessageStatus.UNVERIFIED.value: 2,
    MessageStatus.SUBMITTED.value: 3,
    MessageStatus.SENT.value: 4,
    MessageStatus.DELIVERED.value: 5,
    MessageStatus.READ.value: 6,
    MessageStatus.FAILED.value: 7,
}


class Repository:
    """High-level data access layer over SQLite/SQLAlchemy."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Contacts
    # ------------------------------------------------------------------
    def upsert_contact(self, contact: ContactRecord) -> ContactORM | None:
        if not contact.whatsapp_number_e164:
            return None
        with self.db.session_scope() as session:
            existing = session.scalar(
                select(ContactORM).where(
                    ContactORM.whatsapp_number_e164 == contact.whatsapp_number_e164
                )
            )
            now = datetime.now(timezone.utc)
            if existing:
                existing.name = contact.name
                existing.whatsapp_number_raw = contact.whatsapp_number_raw
                existing.country_code = contact.country_code
                existing.opt_in_status = contact.opt_in_status
                if contact.opt_in_source:
                    existing.opt_in_source = contact.opt_in_source
                if contact.opt_in_status and not existing.opt_in_timestamp:
                    existing.opt_in_timestamp = now
                if contact.customer_service_window_expires_at:
                    existing.customer_service_window_expires_at = (
                        contact.customer_service_window_expires_at
                    )
                existing.extra_fields_json = json.dumps(contact.extra_fields, default=str)
                return existing
            row = ContactORM(
                name=contact.name,
                whatsapp_number_raw=contact.whatsapp_number_raw,
                whatsapp_number_e164=contact.whatsapp_number_e164,
                country_code=contact.country_code,
                opt_in_status=contact.opt_in_status,
                opt_in_source=contact.opt_in_source,
                opt_in_timestamp=now if contact.opt_in_status else None,
                customer_service_window_expires_at=contact.customer_service_window_expires_at,
                extra_fields_json=json.dumps(contact.extra_fields, default=str),
            )
            session.add(row)
            session.flush()
            return row

    def list_contacts(self) -> list[ContactORM]:
        with self.db.session_scope() as session:
            return list(session.scalars(select(ContactORM).order_by(ContactORM.name.asc())).all())

    def delete_contact(self, whatsapp_number_e164: str) -> bool:
        with self.db.session_scope() as session:
            row = session.scalar(
                select(ContactORM).where(
                    ContactORM.whatsapp_number_e164 == whatsapp_number_e164
                )
            )
            if not row:
                return False
            session.delete(row)
            return True

    def set_contact_opt_in(self, e164: str, opt_in: bool, source: str = "manual") -> bool:
        with self.db.session_scope() as session:
            row = session.scalar(
                select(ContactORM).where(ContactORM.whatsapp_number_e164 == e164)
            )
            if not row:
                return False
            row.opt_in_status = opt_in
            row.opt_in_source = source
            row.opt_in_timestamp = datetime.now(timezone.utc) if opt_in else None
            return True

    # ------------------------------------------------------------------
    # Opt-Outs
    # ------------------------------------------------------------------
    def add_opt_out(self, e164: str, reason: str = "", source: str = "manual") -> OptOutORM:
        with self.db.session_scope() as session:
            existing = session.scalar(
                select(OptOutORM).where(OptOutORM.whatsapp_number_e164 == e164)
            )
            if existing:
                existing.reason = reason or existing.reason
                existing.source = source
                return existing
            row = OptOutORM(whatsapp_number_e164=e164, reason=reason, source=source)
            session.add(row)
            # Also reflect opt-out on contact record if present
            contact = session.scalar(
                select(ContactORM).where(ContactORM.whatsapp_number_e164 == e164)
            )
            if contact:
                contact.opt_in_status = False
            session.flush()
            return row

    def remove_opt_out(self, e164: str) -> bool:
        with self.db.session_scope() as session:
            row = session.scalar(
                select(OptOutORM).where(OptOutORM.whatsapp_number_e164 == e164)
            )
            if not row:
                return False
            session.delete(row)
            return True

    def list_opt_outs(self) -> list[OptOutORM]:
        with self.db.session_scope() as session:
            return list(
                session.scalars(select(OptOutORM).order_by(OptOutORM.opted_out_at.desc())).all()
            )

    def get_opt_out_set(self) -> set[str]:
        with self.db.session_scope() as session:
            rows = session.scalars(select(OptOutORM.whatsapp_number_e164)).all()
            return set(rows)

    # ------------------------------------------------------------------
    # Message Templates
    # ------------------------------------------------------------------
    def save_template(
        self,
        *,
        name: str,
        body: str,
        category: str = "utility",
        source: str = "local",
        meta_template_name: str | None = None,
        meta_language: str | None = None,
        meta_status: str | None = None,
        meta_components: list[dict[str, Any]] | None = None,
        default_values: dict[str, str] | None = None,
        link_url: str | None = None,
    ) -> MessageTemplateORM:
        with self.db.session_scope() as session:
            existing = session.scalar(
                select(MessageTemplateORM).where(MessageTemplateORM.name == name)
            )
            if existing:
                existing.body = body
                existing.category = category
                existing.source = source
                existing.meta_template_name = meta_template_name
                existing.meta_language = meta_language
                existing.meta_status = meta_status
                existing.meta_components_json = (
                    json.dumps(meta_components) if meta_components is not None else None
                )
                existing.default_values_json = json.dumps(default_values or {})
                existing.link_url = link_url
                return existing
            row = MessageTemplateORM(
                name=name,
                body=body,
                category=category,
                source=source,
                meta_template_name=meta_template_name,
                meta_language=meta_language,
                meta_status=meta_status,
                meta_components_json=(
                    json.dumps(meta_components) if meta_components is not None else None
                ),
                default_values_json=json.dumps(default_values or {}),
                link_url=link_url,
            )
            session.add(row)
            session.flush()
            return row

    def list_templates(self, source: str | None = None) -> list[MessageTemplateORM]:
        with self.db.session_scope() as session:
            stmt = select(MessageTemplateORM).order_by(MessageTemplateORM.updated_at.desc())
            if source:
                stmt = stmt.where(MessageTemplateORM.source == source)
            return list(session.scalars(stmt).all())

    def get_template_by_name(self, name: str) -> MessageTemplateORM | None:
        with self.db.session_scope() as session:
            return session.scalar(
                select(MessageTemplateORM).where(MessageTemplateORM.name == name)
            )

    def delete_template(self, template_id: int) -> bool:
        with self.db.session_scope() as session:
            row = session.get(MessageTemplateORM, template_id)
            if not row:
                return False
            session.delete(row)
            return True

    # ------------------------------------------------------------------
    # Campaigns & Message Records
    # ------------------------------------------------------------------
    def create_campaign(self, **kwargs: Any) -> CampaignORM:
        with self.db.session_scope() as session:
            campaign = CampaignORM(**kwargs)
            session.add(campaign)
            session.flush()
            return campaign

    def complete_campaign(self, campaign_uid: str, status: str) -> None:
        with self.db.session_scope() as session:
            row = session.scalar(
                select(CampaignORM).where(CampaignORM.campaign_uid == campaign_uid)
            )
            if row:
                row.status = status
                row.completed_at = datetime.now(timezone.utc)

    def list_campaigns(self) -> list[CampaignORM]:
        with self.db.session_scope() as session:
            return list(
                session.scalars(select(CampaignORM).order_by(CampaignORM.created_at.desc())).all()
            )

    def get_message_by_idempotency_key(self, key: str) -> MessageRecordORM | None:
        with self.db.session_scope() as session:
            return session.scalar(
                select(MessageRecordORM).where(MessageRecordORM.idempotency_key == key)
            )

    def record_message(self, **kwargs: Any) -> MessageRecordORM:
        with self.db.session_scope() as session:
            row = MessageRecordORM(**kwargs)
            session.add(row)
            session.flush()
            return row

    def update_message_status(
        self,
        *,
        idempotency_key: str,
        status: str,
        status_evidence: str,
        failure_reason: str | None = None,
        provider_message_id: str | None = None,
        estimated_unit_cost_inr: float | None = None,
    ) -> MessageRecordORM | None:
        """Update an existing message record after send attempt completes."""
        with self.db.session_scope() as session:
            row = session.scalar(
                select(MessageRecordORM).where(
                    MessageRecordORM.idempotency_key == idempotency_key
                )
            )
            if not row:
                return None
            row.status = status
            row.status_evidence = status_evidence
            row.failure_reason = failure_reason
            if provider_message_id is not None:
                row.provider_message_id = provider_message_id
            if estimated_unit_cost_inr is not None:
                row.estimated_unit_cost_inr = estimated_unit_cost_inr
            row.updated_at = datetime.now(timezone.utc)
            return row

    def list_messages(self, campaign_uid: str | None = None) -> list[MessageRecordORM]:
        with self.db.session_scope() as session:
            stmt = select(MessageRecordORM).order_by(MessageRecordORM.created_at.desc())
            if campaign_uid:
                stmt = stmt.where(MessageRecordORM.campaign_uid == campaign_uid)
            return list(session.scalars(stmt).all())

    def update_status_from_webhook(
        self,
        *,
        provider_message_id: str,
        new_status: str,
        raw_payload: dict[str, Any],
        signature_verified: bool,
        recipient_e164: str | None = None,
        error_code: str | None = None,
        error_title: str | None = None,
    ) -> bool:
        """Persist webhook event and update matching message status if verified & non-regressive."""
        with self.db.session_scope() as session:
            event_row = WebhookEventORM(
                provider_message_id=provider_message_id,
                event_status=new_status,
                recipient_number_e164=recipient_e164,
                raw_payload_json=json.dumps(raw_payload),
                signature_verified=signature_verified,
                error_code=error_code,
                error_title=error_title,
            )
            session.add(event_row)

            if not signature_verified:
                return False

            msg = session.scalar(
                select(MessageRecordORM).where(
                    MessageRecordORM.provider_message_id == provider_message_id
                )
            )
            if not msg:
                return False

            current_rank = _STATUS_RANK.get(msg.status, 0)
            new_rank = _STATUS_RANK.get(new_status, 0)
            if new_rank >= current_rank or new_status == MessageStatus.FAILED.value:
                msg.status = new_status
                msg.status_evidence = f"verified_webhook:{new_status}"
                if error_title or error_code:
                    msg.failure_reason = f"{error_code or ''} {error_title or ''}".strip()
                msg.updated_at = datetime.now(timezone.utc)
            return True

    def get_dashboard_metrics(self) -> dict[str, int]:
        with self.db.session_scope() as session:
            total_contacts = session.scalar(select(func.count(ContactORM.id))) or 0
            opted_in_contacts = (
                session.scalar(
                    select(func.count(ContactORM.id)).where(ContactORM.opt_in_status.is_(True))
                )
                or 0
            )
            total_opt_outs = session.scalar(select(func.count(OptOutORM.id))) or 0
            total_templates = session.scalar(select(func.count(MessageTemplateORM.id))) or 0
            total_campaigns = session.scalar(select(func.count(CampaignORM.id))) or 0
            total_messages = session.scalar(select(func.count(MessageRecordORM.id))) or 0

            status_counts: dict[str, int] = {}
            rows = session.execute(
                select(MessageRecordORM.status, func.count(MessageRecordORM.id)).group_by(
                    MessageRecordORM.status
                )
            ).all()
            for status, count in rows:
                status_counts[str(status)] = int(count)

            return {
                "total_contacts": int(total_contacts),
                "opted_in_contacts": int(opted_in_contacts),
                "total_opt_outs": int(total_opt_outs),
                "total_templates": int(total_templates),
                "total_campaigns": int(total_campaigns),
                "total_messages": int(total_messages),
                **{f"status_{s.value}": status_counts.get(s.value, 0) for s in MessageStatus},
            }

    # ------------------------------------------------------------------
    # App Settings
    # ------------------------------------------------------------------
    def set_setting(self, key: str, value: Any) -> None:
        with self.db.session_scope() as session:
            row = session.get(AppSettingORM, key)
            encoded = json.dumps(value)
            if row:
                row.value_json = encoded
            else:
                session.add(AppSettingORM(key=key, value_json=encoded))

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.db.session_scope() as session:
            row = session.get(AppSettingORM, key)
            if not row:
                return default
            try:
                return json.loads(row.value_json)
            except ValueError:
                return default
