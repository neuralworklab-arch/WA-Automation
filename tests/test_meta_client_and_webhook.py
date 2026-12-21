"""Offline unit tests for MetaCloudAPISender and webhook HMAC verification (using HTTPX MockTransport)."""

from __future__ import annotations

import hashlib
import hmac
import json

import httpx

from src.core.models import MessageCategory, MessageStatus, SendRequest
from src.senders.meta_client import MetaCloudAPISender
from src.senders.webhook import (
    process_webhook_payload,
    verify_meta_signature,
    verify_webhook_subscription,
)


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_meta_validation_disabled_until_validated_and_happy_path():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/111"):
            return httpx.Response(
                200,
                json={
                    "id": "111",
                    "display_phone_number": "+91 90000 00001",
                    "verified_name": "Acme Test",
                    "quality_rating": "GREEN",
                    "messaging_limit_tier": "TIER_250",
                },
            )
        if request.url.path.endswith("/222"):
            return httpx.Response(200, json={"id": "222", "name": "Acme WABA", "currency": "INR"})
        if request.url.path.endswith("/222/message_templates"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "name": "payment_due",
                            "language": "en",
                            "status": "APPROVED",
                            "category": "UTILITY",
                            "components": [{"type": "BODY", "text": "Hi {{1}}, pay Rs. {{2}}"}],
                        },
                        {
                            "name": "draft_tpl",
                            "language": "en",
                            "status": "PENDING",
                            "category": "MARKETING",
                            "components": [],
                        },
                    ]
                },
            )
        if request.method == "POST" and request.url.path.endswith("/111/messages"):
            return httpx.Response(200, json={"messages": [{"id": "wamid.abc123"}]})
        return httpx.Response(404, json={"error": {"message": "Not found"}})

    sender = MetaCloudAPISender(
        access_token="EAA_TEST_TOKEN",
        phone_number_id="111",
        waba_id="222",
        graph_api_version="v27.0",
        http_client=_mock_client(handler),
    )

    # Sending before validation must be skipped
    pre_res = sender.send_message(
        SendRequest(
            campaign_uid="C1",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi",
            category=MessageCategory.UTILITY,
            opt_in_verified=True,
        )
    )
    assert pre_res.status == MessageStatus.SKIPPED
    assert pre_res.evidence == "meta_not_validated"

    status = sender.validate_connection()
    assert status.connected is True
    assert status.details["messaging_limit_tier"] == "TIER_250"

    tpls = sender.fetch_approved_templates()
    assert len(tpls) == 1
    assert tpls[0].name == "payment_due"
    assert tpls[0].body_variable_count == 2

    # Free-form message outside 24h window must fail cleanly without HTTP send
    win_closed = sender.send_message(
        SendRequest(
            campaign_uid="C1",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi",
            category=MessageCategory.UTILITY,
            opt_in_verified=True,
            customer_service_window_open=False,
        )
    )
    assert win_closed.status == MessageStatus.FAILED
    assert win_closed.error_code == "WINDOW_CLOSED"

    # Approved template send succeeds -> status is SUBMITTED (not fabricated DELIVERED)
    sent_res = sender.send_message(
        SendRequest(
            campaign_uid="C1",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi Test, pay Rs. 100",
            category=MessageCategory.UTILITY,
            opt_in_verified=True,
            meta_template_name="payment_due",
            meta_body_parameters=["Test", "100"],
        )
    )
    assert sent_res.status == MessageStatus.SUBMITTED
    assert sent_res.provider_message_id == "wamid.abc123"


def test_meta_rate_limit_and_timeout_uncertain_outcome():
    def rl_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"id": "1"})
        return httpx.Response(429, json={"error": {"code": 130429, "message": "Throughput hit"}})

    rl_sender = MetaCloudAPISender(
        access_token="T", phone_number_id="1", waba_id="1", http_client=_mock_client(rl_handler)
    )
    rl_sender.validate_connection()
    res = rl_sender.send_message(
        SendRequest(
            campaign_uid="C2",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi",
            opt_in_verified=True,
            meta_template_name="tpl",
        )
    )
    assert res.status == MessageStatus.FAILED
    assert res.evidence == "meta_rate_limit"

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(200, json={"id": "1"})
        raise httpx.ReadTimeout("timed out")

    to_sender = MetaCloudAPISender(
        access_token="T", phone_number_id="1", waba_id="1", http_client=_mock_client(timeout_handler)
    )
    to_sender.validate_connection()
    to_res = to_sender.send_message(
        SendRequest(
            campaign_uid="C2",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi",
            opt_in_verified=True,
            meta_template_name="tpl",
        )
    )
    assert to_res.status == MessageStatus.UNVERIFIED
    assert to_res.uncertain_outcome is True


def test_webhook_challenge_and_signature_verification(temp_db):
    ok, body = verify_webhook_subscription(
        {"hub.mode": ["subscribe"], "hub.verify_token": ["tok"], "hub.challenge": ["12345"]},
        "tok",
    )
    assert ok and body == "12345"

    ok_bad, _ = verify_webhook_subscription(
        {"hub.mode": ["subscribe"], "hub.verify_token": ["wrong"], "hub.challenge": ["12345"]},
        "tok",
    )
    assert not ok_bad

    cmp_row = temp_db.create_campaign(
        campaign_uid="CMP-WH", name="WH", sending_mode="meta_api", status="running"
    )
    temp_db.record_message(
        campaign_id=cmp_row.id,
        campaign_uid="CMP-WH",
        idempotency_key="idem-wh",
        recipient_name="Aarav",
        recipient_number_e164="+919000000001",
        personalized_message="Hi",
        sending_mode="meta_api",
        status="submitted",
        provider_message_id="wamid.wh1",
    )

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "statuses": [
                                {
                                    "id": "wamid.wh1",
                                    "status": "delivered",
                                    "recipient_id": "919000000001",
                                }
                            ]
                        }
                    }
                ]
            }
        ]
    }
    raw_body = json.dumps(payload).encode("utf-8")
    secret = "my-app-secret"
    sig = "sha256=" + hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()

    assert verify_meta_signature(raw_body, sig, secret) is True
    assert verify_meta_signature(raw_body, "sha256=bad", secret) is False

    bad_res = process_webhook_payload(
        raw_body=raw_body, signature_header="sha256=bad", app_secret=secret, repo=temp_db
    )
    assert bad_res["ok"] is False

    good_res = process_webhook_payload(
        raw_body=raw_body, signature_header=sig, app_secret=secret, repo=temp_db
    )
    assert good_res["ok"] is True and good_res["processed"] == 1
    assert temp_db.list_messages()[0].status == "delivered"
