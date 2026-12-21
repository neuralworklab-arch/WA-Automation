"""Offline unit tests for thread-safe persistent PlaywrightWhatsAppSender."""

from __future__ import annotations

import threading
from pathlib import Path
from unittest.mock import MagicMock

from src.core.models import MessageStatus, SendingMode, SendRequest
from src.senders.playwright_sender import (
    PlaywrightWhatsAppSender,
    _extract_status_from_bubble,
    build_whatsapp_web_send_url,
    get_persistent_playwright_sender,
)


def test_build_whatsapp_web_send_url():
    url = build_whatsapp_web_send_url("+919000000001", "Hello Aarav, Rs. 500 due!")
    assert url.startswith("https://web.whatsapp.com/send?phone=919000000001&text=")
    assert "Hello%20Aarav" in url


def test_playwright_sender_works_independently_and_enforces_safeguards(tmp_path: Path):
    session_dir = tmp_path / "wa_session"
    sender = PlaywrightWhatsAppSender(session_dir=session_dir)
    assert sender.mode == SendingMode.PLAYWRIGHT_WEB
    assert sender.has_saved_session() is False

    status = sender.validate_connection()
    assert status.connected is False
    assert status.label == "Not Logged In"

    # Saved session files alone must NEVER report connected=True!
    session_dir.mkdir(parents=True)
    (session_dir / "Default").write_text("saved", encoding="utf-8")
    saved_status = sender.validate_connection()
    assert saved_status.connected is False
    assert "Browser Closed" in saved_status.label

    # Without opt-in, send must skip cleanly without opening Chromium
    res = sender.send_message(
        SendRequest(
            campaign_uid="C-PW",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi",
            opt_in_verified=False,
        )
    )
    assert res.status == MessageStatus.SKIPPED
    assert res.evidence == "opt_in_missing"

    # Empty message fails cleanly before launching browser
    res_empty = sender.send_message(
        SendRequest(
            campaign_uid="C-PW",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="   ",
            opt_in_verified=True,
        )
    )
    assert res_empty.status == MessageStatus.FAILED
    assert res_empty.error_code == "EMPTY_MESSAGE"
    assert res_empty.uncertain_outcome is False

    # Disconnected pre-send returns FAILED (not UNVERIFIED since nothing was submitted!)
    res_disc = sender.send_message(
        SendRequest(
            campaign_uid="C-PW",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hello consenting test user",
            opt_in_verified=True,
        )
    )
    assert res_disc.status == MessageStatus.FAILED
    assert res_disc.error_code == "DISCONNECTED"
    assert res_disc.uncertain_outcome is False

    # Cancellation flag skips cleanly without opening Chromium
    sender.cancel()
    res_cancel = sender.send_message(
        SendRequest(
            campaign_uid="C-PW",
            recipient_name="Test",
            recipient_number_e164="+919000000001",
            message_text="Hi",
            opt_in_verified=True,
        )
    )
    assert res_cancel.status == MessageStatus.SKIPPED
    assert res_cancel.evidence == "campaign_cancelled"

    # Logout deletes session directory
    assert sender.has_saved_session() is True
    sender.logout()
    assert not session_dir.exists()


def test_singleton_registry_and_single_worker_thread_affinity(tmp_path: Path):
    s_dir = tmp_path / "persistent_profile"
    s1 = get_persistent_playwright_sender(session_dir=s_dir)
    s2 = get_persistent_playwright_sender(session_dir=s_dir)
    assert s1 is s2

    worker_thread_ids: list[int] = []
    caller_thread_ids: list[int] = []

    def invoke_from_new_thread() -> None:
        caller_thread_ids.append(threading.get_ident())
        tid = s1._worker.call(lambda: threading.get_ident(), timeout=5.0)
        worker_thread_ids.append(tid)

    t1 = threading.Thread(target=invoke_from_new_thread)
    t2 = threading.Thread(target=invoke_from_new_thread)
    t1.start()
    t1.join()
    t2.start()
    t2.join()

    # Different Streamlit rerun threads, SAME single Playwright owner thread!
    assert len(set(caller_thread_ids)) == 2
    assert len(set(worker_thread_ids)) == 1


def test_extract_status_from_bubble_indicators():
    def make_bubble(aria_labels: list[str], icons: list[str] = ()):
        bubble = MagicMock()
        spans = MagicMock()
        spans.count.return_value = len(aria_labels)
        spans.nth.side_effect = lambda i: MagicMock(get_attribute=lambda _k, lbl=aria_labels[i]: lbl)

        def locator_side_effect(sel: str):
            if sel == "span[aria-label]":
                return spans
            m = MagicMock()
            m.count.return_value = 1 if any(f'"{ic}"' in sel for ic in icons) else 0
            return m

        bubble.locator.side_effect = locator_side_effect
        return bubble

    assert _extract_status_from_bubble(make_bubble(["Read"])) == "read"
    assert _extract_status_from_bubble(make_bubble([" Delivered "])) == "delivered"
    assert _extract_status_from_bubble(make_bubble([" Sent "])) == "sent"
    assert _extract_status_from_bubble(make_bubble(["Pending"])) == "pending"
    assert _extract_status_from_bubble(make_bubble([], icons=["msg-dblcheck-ack"])) == "read"
    assert _extract_status_from_bubble(make_bubble([], icons=["msg-dblcheck"])) == "delivered"
    assert _extract_status_from_bubble(make_bubble([], icons=["status-dblcheck"])) == "delivered"
    assert _extract_status_from_bubble(make_bubble([], icons=["check-double"])) == "delivered"
    assert _extract_status_from_bubble(make_bubble([], icons=["msg-check"])) == "sent"
    assert _extract_status_from_bubble(make_bubble([], icons=["status-check"])) == "sent"
    assert _extract_status_from_bubble(make_bubble([], icons=["status-time"])) == "pending"
    assert _extract_status_from_bubble(make_bubble([])) is None


def test_normalize_text_strips_zero_width_and_nbsp():
    from src.senders.playwright_sender import _normalize_text

    assert _normalize_text("\u200b\xa0 Hello   Aarav\n\tWorld \ufeff") == "hello aarav world"
    assert _normalize_text("\u200b\u200c\n ") == ""
