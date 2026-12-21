"""Campaign manager: pre-send summaries, idempotent duplicate-send prevention, safe execution."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from src.core.exceptions import ConfigurationError, ValidationError
from src.core.logging_setup import get_logger
from src.core.models import (
    ContactRecord,
    ExcelValidationReport,
    MessageCategory,
    MessageStatus,
    PreSendSummary,
    PricingConfig,
    SendingMode,
    SendRequest,
    SendResult,
)
from src.core.security import mask_phone_number
from src.db.repository import Repository
from src.messaging.cost_estimator import estimate_cost
from src.messaging.links import validate_whatsapp_link
from src.messaging.personalization import map_meta_template_parameters, personalize_message
from src.senders.base import BaseSender

logger = get_logger("campaign_manager")


def make_idempotency_key(campaign_uid: str, recipient_e164: str) -> str:
    """Deterministic unique key preventing duplicate sends within a campaign across retries."""
    raw = f"{campaign_uid.strip()}::{recipient_e164.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:48]


def _is_window_open(expires_at: datetime | None) -> bool:
    if expires_at is None:
        return False
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at > datetime.now(timezone.utc)


class CampaignManager:
    """Coordinates pre-send confirmation, opt-out enforcement, idempotency, and execution."""

    def __init__(self, repo: Repository, pricing_config: PricingConfig) -> None:
        self.repo = repo
        self.pricing_config = pricing_config

    def build_pre_send_summary(
        self,
        *,
        sending_mode: SendingMode,
        report: ExcelValidationReport,
        template_body: str,
        default_values: dict[str, str] | None = None,
        skip_incomplete: bool = True,
        link_url: str | None = None,
        message_category: MessageCategory = MessageCategory.UTILITY,
        include_gst: bool = True,
        sample_limit: int = 3,
    ) -> PreSendSummary:
        """Build complete pre-send confirmation snapshot before any real submission."""
        opt_outs = self.repo.get_opt_out_set()
        warnings: list[str] = []

        link_type = None
        clean_link = (link_url or "").strip() or None
        if clean_link:
            link_res = validate_whatsapp_link(clean_link)
            if not link_res.is_valid_format:
                warnings.append(f"Invalid link format: {link_res.reason}")
            else:
                link_type = link_res.link_type
                warnings.append(link_res.active_status_note)

        eligible_contacts: list[ContactRecord] = []
        missing_opt_in = 0
        opted_out_live = 0
        for contact in report.valid_contacts:
            if contact.is_duplicate:
                continue
            if contact.is_opted_out or (
                contact.whatsapp_number_e164 and contact.whatsapp_number_e164 in opt_outs
            ):
                opted_out_live += 1
                continue
            if not contact.opt_in_status:
                missing_opt_in += 1
                continue
            eligible_contacts.append(contact)

        if missing_opt_in > 0:
            warnings.append(
                f"{missing_opt_in} valid contact(s) lack verified opt-in and will be excluded."
            )
        if sending_mode == SendingMode.PLAYWRIGHT_WEB:
            warnings.append(
                "Unofficial browser automation mode: may break on WhatsApp Web changes or risk account restrictions."
            )

        samples: list[dict[str, str]] = []
        for contact in eligible_contacts[:sample_limit]:
            rendered = personalize_message(
                template_body=template_body,
                contact=contact,
                available_headers=report.headers,
                default_values=default_values,
                skip_incomplete=skip_incomplete,
                link_url=clean_link,
            )
            samples.append(
                {
                    "name": contact.name,
                    "number": contact.whatsapp_number_e164 or contact.whatsapp_number_raw,
                    "message": rendered.rendered_text,
                    "note": rendered.skip_reason or "Ready",
                }
            )

        cost = estimate_cost(
            mode=sending_mode,
            recipient_count=len(eligible_contacts),
            config=self.pricing_config,
            category=message_category,
            include_gst=include_gst,
        )

        return PreSendSummary(
            sending_mode=sending_mode,
            total_uploaded=report.total_rows,
            valid_count=len(report.valid_contacts),
            invalid_count=len(report.invalid_contacts),
            duplicate_count=len(report.duplicate_contacts),
            opted_out_count=len(report.opted_out_contacts) + opted_out_live,
            missing_opt_in_count=missing_opt_in,
            eligible_count=len(eligible_contacts),
            sample_messages=samples,
            link_url=clean_link,
            link_type=link_type,
            estimated_cost=cost,
            consent_verified=(len(eligible_contacts) > 0 and missing_opt_in == 0),
            warnings=warnings,
        )

    def execute_campaign(
        self,
        *,
        campaign_name: str,
        sender: BaseSender,
        report: ExcelValidationReport,
        template_body: str,
        pre_send_confirmed: bool,
        consent_confirmed: bool,
        campaign_uid: str | None = None,
        template_name: str | None = None,
        message_category: MessageCategory = MessageCategory.UTILITY,
        default_values: dict[str, str] | None = None,
        skip_incomplete: bool = True,
        link_url: str | None = None,
        meta_template_name: str | None = None,
        meta_language: str = "en",
        meta_param_mapping: list[str] | None = None,
        meta_button_url_param: str | None = None,
        include_gst: bool = True,
        progress_callback: Callable[[int, int, str], None] | None = None,
    ) -> dict[str, Any]:
        """Execute a confirmed campaign with strict opt-out, consent, and duplicate-send safeguards."""
        if not pre_send_confirmed:
            raise ValidationError("Explicit pre-send confirmation is required before sending.")
        if not consent_confirmed:
            raise ValidationError("Recipient consent verification is required before sending.")
        if sender.mode == SendingMode.META_API and not getattr(sender, "is_validated", False):
            raise ConfigurationError(
                "Meta Cloud API sending is disabled until credentials are successfully validated."
            )

        uid = campaign_uid or f"CMP-{uuid.uuid4().hex[:10].upper()}"
        opt_outs = self.repo.get_opt_out_set()

        summary = self.build_pre_send_summary(
            sending_mode=sender.mode,
            report=report,
            template_body=template_body,
            default_values=default_values,
            skip_incomplete=skip_incomplete,
            link_url=link_url,
            message_category=message_category,
            include_gst=include_gst,
        )

        # Create campaign row if this UID hasn't been created yet (allows safe resume of skipped items)
        existing_campaigns = {c.campaign_uid: c for c in self.repo.list_campaigns()}
        if uid in existing_campaigns:
            campaign = existing_campaigns[uid]
        else:
            campaign = self.repo.create_campaign(
                campaign_uid=uid,
                name=campaign_name.strip() or uid,
                sending_mode=sender.mode.value,
                template_name=meta_template_name or template_name,
                message_category=(
                    message_category.value if sender.mode == SendingMode.META_API else None
                ),
                link_url=(link_url or "").strip() or None,
                total_uploaded=summary.total_uploaded,
                valid_count=summary.valid_count,
                invalid_count=summary.invalid_count,
                duplicate_count=summary.duplicate_count,
                opted_out_count=summary.opted_out_count,
                eligible_count=summary.eligible_count,
                estimated_cost_inr=summary.estimated_cost.total_estimated_inr,
                consent_confirmed=consent_confirmed,
                pre_send_confirmed=pre_send_confirmed,
                status="running",
            )

        unit_cost = (
            summary.estimated_cost.unit_meta_rate_inr
            if sender.mode == SendingMode.META_API
            else 0.0
        )

        counts = {
            MessageStatus.SENDING.value: 0,
            MessageStatus.SUBMITTED.value: 0,
            MessageStatus.SENT.value: 0,
            MessageStatus.DELIVERED.value: 0,
            MessageStatus.READ.value: 0,
            MessageStatus.FAILED.value: 0,
            MessageStatus.SKIPPED.value: 0,
            MessageStatus.UNVERIFIED.value: 0,
            "duplicate_prevented": 0,
        }

        targets = [c for c in report.valid_contacts if not c.is_duplicate]
        total = len(targets)

        for idx, contact in enumerate(targets, start=1):
            e164 = contact.whatsapp_number_e164 or ""
            idem_key = make_idempotency_key(uid, e164)

            if progress_callback:
                progress_callback(idx, total, mask_phone_number(e164))

            # Duplicate-send prevention across retries: never re-send existing record
            # (especially uncertain/unverified outcomes — never blindly retry!)
            existing_rec = self.repo.get_message_by_idempotency_key(idem_key)
            if existing_rec is not None:
                counts["duplicate_prevented"] += 1
                logger.info(
                    "Skipped duplicate/existing record in %s for %s (prior status: %s)",
                    uid,
                    mask_phone_number(e164),
                    existing_rec.status,
                )
                continue

            # Live opt-out check immediately before send
            if contact.is_opted_out or e164 in opt_outs:
                self._persist_result(
                    campaign_id=campaign.id,
                    campaign_uid=uid,
                    idem_key=idem_key,
                    contact=contact,
                    message_text="",
                    mode=sender.mode,
                    category=message_category,
                    result=SendResult(
                        status=MessageStatus.SKIPPED,
                        evidence="opt_out_enforced",
                        failure_reason="Recipient is on the opt-out list.",
                    ),
                    unit_cost=0.0,
                )
                counts[MessageStatus.SKIPPED.value] += 1
                continue

            if not contact.opt_in_status:
                self._persist_result(
                    campaign_id=campaign.id,
                    campaign_uid=uid,
                    idem_key=idem_key,
                    contact=contact,
                    message_text="",
                    mode=sender.mode,
                    category=message_category,
                    result=SendResult(
                        status=MessageStatus.SKIPPED,
                        evidence="opt_in_missing",
                        failure_reason="Recipient opt-in not verified.",
                    ),
                    unit_cost=0.0,
                )
                counts[MessageStatus.SKIPPED.value] += 1
                continue

            # Render personalized text
            rendered = personalize_message(
                template_body=template_body,
                contact=contact,
                available_headers=report.headers,
                default_values=default_values,
                skip_incomplete=skip_incomplete,
                link_url=link_url if not meta_template_name else None,
            )
            if rendered.skipped:
                self._persist_result(
                    campaign_id=campaign.id,
                    campaign_uid=uid,
                    idem_key=idem_key,
                    contact=contact,
                    message_text=rendered.rendered_text,
                    mode=sender.mode,
                    category=message_category,
                    result=SendResult(
                        status=MessageStatus.SKIPPED,
                        evidence="incomplete_personalization",
                        failure_reason=rendered.skip_reason,
                    ),
                    unit_cost=0.0,
                )
                counts[MessageStatus.SKIPPED.value] += 1
                continue

            meta_body_params: list[str] = []
            if meta_template_name and meta_param_mapping:
                meta_body_params, missing_cols = map_meta_template_parameters(
                    contact=contact,
                    param_mapping=meta_param_mapping,
                    default_values=default_values,
                )
                if missing_cols and skip_incomplete:
                    self._persist_result(
                        campaign_id=campaign.id,
                        campaign_uid=uid,
                        idem_key=idem_key,
                        contact=contact,
                        message_text=rendered.rendered_text,
                        mode=sender.mode,
                        category=message_category,
                        result=SendResult(
                            status=MessageStatus.SKIPPED,
                            evidence="missing_meta_template_vars",
                            failure_reason=f"Missing Meta template variable(s): {', '.join(missing_cols)}",
                        ),
                        unit_cost=0.0,
                    )
                    counts[MessageStatus.SKIPPED.value] += 1
                    continue

            req = SendRequest(
                campaign_uid=uid,
                recipient_name=contact.name,
                recipient_number_e164=e164,
                message_text=rendered.rendered_text,
                category=message_category if sender.mode == SendingMode.META_API else None,
                opt_in_verified=contact.opt_in_status,
                customer_service_window_open=_is_window_open(
                    contact.customer_service_window_expires_at
                ),
                meta_template_name=meta_template_name,
                meta_language=meta_language,
                meta_body_parameters=meta_body_params,
                meta_button_url_param=meta_button_url_param,
            )

            # Persist as SENDING immediately before invoking sender to guard against duplicate retries on crashes
            self._persist_result(
                campaign_id=campaign.id,
                campaign_uid=uid,
                idem_key=idem_key,
                contact=contact,
                message_text=rendered.rendered_text,
                mode=sender.mode,
                category=message_category,
                result=SendResult(
                    status=MessageStatus.SENDING,
                    evidence="dispatch_in_progress",
                ),
                unit_cost=0.0,
            )

            result = sender.send_message(req)
            billable_statuses = (
                MessageStatus.SUBMITTED,
                MessageStatus.SENT,
                MessageStatus.DELIVERED,
                MessageStatus.READ,
            )
            self.repo.update_message_status(
                idempotency_key=idem_key,
                status=result.status.value,
                status_evidence=result.evidence,
                failure_reason=result.failure_reason,
                provider_message_id=result.provider_message_id,
                estimated_unit_cost_inr=(
                    unit_cost if result.status in billable_statuses else 0.0
                ),
            )
            counts[result.status.value] = counts.get(result.status.value, 0) + 1

        final_status = "completed"
        self.repo.complete_campaign(uid, final_status)
        return {"campaign_uid": uid, "counts": counts}

    def _persist_result(
        self,
        *,
        campaign_id: int,
        campaign_uid: str,
        idem_key: str,
        contact: ContactRecord,
        message_text: str,
        mode: SendingMode,
        category: MessageCategory,
        result: SendResult,
        unit_cost: float,
    ) -> None:
        self.repo.record_message(
            campaign_id=campaign_id,
            campaign_uid=campaign_uid,
            idempotency_key=idem_key,
            recipient_name=contact.name,
            recipient_number_e164=contact.whatsapp_number_e164 or contact.whatsapp_number_raw,
            personalized_message=message_text,
            sending_mode=mode.value,
            message_category=category.value if mode == SendingMode.META_API else None,
            status=result.status.value,
            status_evidence=result.evidence,
            failure_reason=result.failure_reason,
            provider_message_id=result.provider_message_id,
            estimated_unit_cost_inr=unit_cost,
        )
