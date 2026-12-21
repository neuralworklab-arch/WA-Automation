"""Unit tests for SQLite/SQLAlchemy repository, templates, opt-outs, and non-regressive webhook status updates."""

from __future__ import annotations

from src.contacts.opt_out import OptOutService
from src.core.models import ContactRecord, MessageStatus
from src.messaging.templates import TemplateService


def test_contact_and_opt_out_enforcement(temp_db):
    contact = ContactRecord(
        name="Aarav",
        whatsapp_number_raw="+919876543210",
        whatsapp_number_e164="+919876543210",
        opt_in_status=True,
    )
    temp_db.upsert_contact(contact)
    assert len(temp_db.list_contacts()) == 1

    oo_svc = OptOutService(temp_db)
    oo_svc.add("9876543210", reason="STOP")
    assert oo_svc.is_opted_out("+919876543210")

    # Adding to opt-out sets contact opt_in_status to False
    refreshed = temp_db.list_contacts()[0]
    assert refreshed.opt_in_status is False

    oo_svc.remove("+919876543210")
    assert not oo_svc.is_opted_out("+919876543210")


def test_template_crud(temp_db):
    svc = TemplateService(temp_db)
    tpl = svc.save_local_template(
        name="Payment Reminder",
        body="Hello {name}, amount Rs. {amount}",
        category="utility",
        link_url="https://chat.whatsapp.com/AbCdEfGhIjKlMnOp",
    )
    assert len(svc.list_templates("local")) == 1
    assert svc.delete_template(tpl.id) is True
    assert len(svc.list_templates("local")) == 0


def test_webhook_status_progression_is_non_regressive(temp_db):
    cmp_row = temp_db.create_campaign(
        campaign_uid="CMP-TEST1", name="Test", sending_mode="meta_api", status="running"
    )
    temp_db.record_message(
        campaign_id=cmp_row.id,
        campaign_uid="CMP-TEST1",
        idempotency_key="idem-1",
        recipient_name="Aarav",
        recipient_number_e164="+919876543210",
        personalized_message="Hi",
        sending_mode="meta_api",
        status=MessageStatus.SUBMITTED.value,
        provider_message_id="wamid.123",
    )

    # Unverified signature must NOT update message status
    updated_unverified = temp_db.update_status_from_webhook(
        provider_message_id="wamid.123",
        new_status="delivered",
        raw_payload={"id": "wamid.123", "status": "delivered"},
        signature_verified=False,
    )
    assert updated_unverified is False
    assert temp_db.list_messages()[0].status == "submitted"

    # Verified READ advances status
    assert temp_db.update_status_from_webhook(
        provider_message_id="wamid.123",
        new_status="read",
        raw_payload={"id": "wamid.123", "status": "read"},
        signature_verified=True,
    )
    assert temp_db.list_messages()[0].status == "read"

    # Out-of-order SENT must NOT regress READ back to SENT
    temp_db.update_status_from_webhook(
        provider_message_id="wamid.123",
        new_status="sent",
        raw_payload={"id": "wamid.123", "status": "sent"},
        signature_verified=True,
    )
    assert temp_db.list_messages()[0].status == "read"
