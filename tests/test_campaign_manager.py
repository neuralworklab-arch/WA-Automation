"""Unit tests for CampaignManager pre-send summary, duplicate-send prevention, and reports."""

from __future__ import annotations

import pytest

from src.campaigns.manager import CampaignManager, make_idempotency_key
from src.campaigns.reporter import export_messages_to_csv_bytes, export_messages_to_excel_bytes
from src.core.exceptions import ValidationError
from src.core.models import (
    ConnectionStatus,
    ContactRecord,
    ExcelValidationReport,
    MessageCategory,
    MessageStatus,
    SendingMode,
    SendRequest,
    SendResult,
)
from src.senders.base import BaseSender


class _StubSenderForUnitTest(BaseSender):
    """Minimal in-test stub verifying CampaignManager orchestration without network/browser."""

    def __init__(self, uncertain_for: set[str] | None = None) -> None:
        self.calls: list[str] = []
        self.is_validated = True
        self.uncertain_for = uncertain_for or set()

    @property
    def mode(self) -> SendingMode:
        return SendingMode.META_API

    def validate_connection(self) -> ConnectionStatus:
        return ConnectionStatus(mode=self.mode, connected=True, label="ok")

    def send_message(self, request: SendRequest) -> SendResult:
        self.calls.append(request.recipient_number_e164)
        if request.recipient_number_e164 in self.uncertain_for:
            return SendResult(
                status=MessageStatus.UNVERIFIED,
                evidence="timeout_uncertain",
                uncertain_outcome=True,
                failure_reason="Timed out waiting for response",
            )
        return SendResult(
            status=MessageStatus.SUBMITTED,
            provider_message_id=f"wamid.{len(self.calls)}",
            evidence="meta_api_accepted",
        )

    def cancel(self) -> None:
        pass

    def logout(self) -> None:
        pass


def _sample_report() -> ExcelValidationReport:
    return ExcelValidationReport(
        filename="sample.xlsx",
        headers=["name", "whatsapp_number", "amount", "opt_in"],
        extra_columns=["amount", "opt_in"],
        total_rows=4,
        valid_contacts=[
            ContactRecord(
                name="Alice",
                whatsapp_number_raw="+919000000001",
                whatsapp_number_e164="+919000000001",
                opt_in_status=True,
                extra_fields={"amount": 500},
            ),
            ContactRecord(
                name="Bob Uncertain",
                whatsapp_number_raw="+919000000002",
                whatsapp_number_e164="+919000000002",
                opt_in_status=True,
                extra_fields={"amount": 750},
            ),
            ContactRecord(
                name="Charlie NoOptIn",
                whatsapp_number_raw="+919000000003",
                whatsapp_number_e164="+919000000003",
                opt_in_status=False,
                extra_fields={"amount": 100},
            ),
        ],
        invalid_contacts=[],
        duplicate_contacts=[],
        opted_out_contacts=[],
    )


def test_confirmation_required(temp_db, pricing_config):
    mgr = CampaignManager(temp_db, pricing_config)
    sender = _StubSenderForUnitTest()
    with pytest.raises(ValidationError):
        mgr.execute_campaign(
            campaign_name="C1",
            sender=sender,
            report=_sample_report(),
            template_body="Hi {name}",
            pre_send_confirmed=False,
            consent_confirmed=True,
        )
    with pytest.raises(ValidationError):
        mgr.execute_campaign(
            campaign_name="C1",
            sender=sender,
            report=_sample_report(),
            template_body="Hi {name}",
            pre_send_confirmed=True,
            consent_confirmed=False,
        )


def test_duplicate_prevention_and_no_blind_retry_on_uncertain(temp_db, pricing_config):
    mgr = CampaignManager(temp_db, pricing_config)
    sender = _StubSenderForUnitTest(uncertain_for={"+919000000002"})
    report = _sample_report()

    summary = mgr.build_pre_send_summary(
        sending_mode=SendingMode.META_API,
        report=report,
        template_body="Hi {name}, Rs. {amount}",
        message_category=MessageCategory.UTILITY,
    )
    assert summary.eligible_count == 2
    assert summary.missing_opt_in_count == 1

    first = mgr.execute_campaign(
        campaign_uid="CMP-IDEM-1",
        campaign_name="Idem Test",
        sender=sender,
        report=report,
        template_body="Hi {name}, Rs. {amount}",
        pre_send_confirmed=True,
        consent_confirmed=True,
    )
    assert first["counts"]["submitted"] == 1
    assert first["counts"]["unverified"] == 1
    assert first["counts"]["skipped"] == 1
    assert len(sender.calls) == 2

    # Re-running the same campaign UID must NOT re-send submitted OR uncertain messages
    second = mgr.execute_campaign(
        campaign_uid="CMP-IDEM-1",
        campaign_name="Idem Test",
        sender=sender,
        report=report,
        template_body="Hi {name}, Rs. {amount}",
        pre_send_confirmed=True,
        consent_confirmed=True,
    )
    assert second["counts"]["duplicate_prevented"] == 3
    assert len(sender.calls) == 2  # Zero new sends!

    # Export CSV & Excel bytes succeed
    msgs = temp_db.list_messages("CMP-IDEM-1")
    csv_bytes = export_messages_to_csv_bytes(msgs)
    xlsx_bytes = export_messages_to_excel_bytes(msgs)
    assert b"CMP-IDEM-1" in csv_bytes
    assert xlsx_bytes.startswith(b"PK\x03\x04")
    assert make_idempotency_key("A", "+91123") == make_idempotency_key("A", "+91123")
