"""Meta WhatsApp Cloud API Webhook verification & delivery/read status ingestion."""

from __future__ import annotations

import hashlib
import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from src.core.logging_setup import get_logger
from src.core.models import MessageStatus
from src.db.repository import Repository

logger = get_logger("webhook")

_META_STATUS_MAP: dict[str, str] = {
    "sent": MessageStatus.SENT.value,
    "delivered": MessageStatus.DELIVERED.value,
    "read": MessageStatus.READ.value,
    "failed": MessageStatus.FAILED.value,
}


def verify_meta_signature(raw_body: bytes, signature_header: str | None, app_secret: str) -> bool:
    """Verify Meta X-Hub-Signature-256 HMAC-SHA256 header using constant-time comparison."""
    if not app_secret or not signature_header:
        return False
    if not signature_header.startswith("sha256="):
        return False
    received = signature_header.removeprefix("sha256=").strip()
    expected = hmac.new(app_secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)


def verify_webhook_subscription(
    query_params: dict[str, list[str]], verify_token: str
) -> tuple[bool, str]:
    """Validate Meta webhook GET challenge handshake."""
    mode = (query_params.get("hub.mode") or [""])[0]
    token = (query_params.get("hub.verify_token") or [""])[0]
    challenge = (query_params.get("hub.challenge") or [""])[0]
    if not verify_token:
        return False, "Server verify token is not configured."
    if mode == "subscribe" and hmac.compare_digest(token, verify_token):
        return True, challenge
    return False, "Webhook verification failed."


def process_webhook_payload(
    *,
    raw_body: bytes,
    signature_header: str | None,
    app_secret: str,
    repo: Repository,
) -> dict[str, Any]:
    """Verify signature, parse delivery/read statuses, and persist verified evidence."""
    sig_ok = verify_meta_signature(raw_body, signature_header, app_secret)
    if not sig_ok:
        logger.warning("Rejected webhook POST: invalid or missing X-Hub-Signature-256.")
        return {"ok": False, "reason": "invalid_signature", "processed": 0}

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {"ok": False, "reason": "invalid_json", "processed": 0}

    processed = 0
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            value = change.get("value", {}) or {}
            for st in value.get("statuses", []) or []:
                wamid = str(st.get("id", "")).strip()
                raw_status = str(st.get("status", "")).lower().strip()
                mapped_status = _META_STATUS_MAP.get(raw_status)
                if not wamid or not mapped_status:
                    continue
                recipient = str(st.get("recipient_id", "")).strip()
                recipient_e164 = f"+{recipient}" if recipient and not recipient.startswith("+") else recipient
                errors = st.get("errors") or []
                err_code = str(errors[0].get("code", "")) if errors else None
                err_title = str(errors[0].get("title", "")) if errors else None
                repo.update_status_from_webhook(
                    provider_message_id=wamid,
                    new_status=mapped_status,
                    raw_payload=st,
                    signature_verified=True,
                    recipient_e164=recipient_e164 or None,
                    error_code=err_code,
                    error_title=err_title,
                )
                processed += 1

    logger.info("Processed %d verified webhook status event(s).", processed)
    return {"ok": True, "processed": processed}


def create_webhook_server(
    *,
    host: str,
    port: int,
    verify_token: str,
    app_secret: str,
    repo: Repository,
) -> ThreadingHTTPServer:
    """Create a stdlib ThreadingHTTPServer handling Meta GET verification and POST status updates."""

    class WebhookHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            logger.debug("Webhook HTTP: " + format, *args)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/webhook":
                self.send_response(404)
                self.end_headers()
                return
            ok, body = verify_webhook_subscription(parse_qs(parsed.query), verify_token)
            self.send_response(200 if ok else 403)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            if parsed.path != "/webhook":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(min(length, 2 * 1024 * 1024))
            result = process_webhook_payload(
                raw_body=raw_body,
                signature_header=self.headers.get("X-Hub-Signature-256"),
                app_secret=app_secret,
                repo=repo,
            )
            status_code = 200 if result.get("ok") else 403
            resp_bytes = json.dumps(result).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(resp_bytes)

    return ThreadingHTTPServer((host, port), WebhookHandler)
