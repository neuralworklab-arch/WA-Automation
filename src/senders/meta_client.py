"""Mode A: Official Meta WhatsApp Cloud API client using HTTPX."""

from __future__ import annotations

import re
import threading
from typing import Any

import httpx

from src.core.exceptions import (
    ConfigurationError,
    MetaAPIError,
    RateLimitError,
)
from src.core.logging_setup import get_logger
from src.core.models import (
    ConnectionStatus,
    MessageCategory,
    MessageStatus,
    MetaTemplate,
    SendingMode,
    SendRequest,
    SendResult,
)
from src.core.security import mask_phone_number
from src.senders.base import BaseSender

logger = get_logger("meta_client")

# Meta Cloud API error codes indicating rate / messaging limit issues
_RATE_LIMIT_CODES = {130429, 131048, 131056, 80007, 4, 17, 32, 613}
# Meta Cloud API error codes indicating template / window / recipient issues
_RECIPIENT_POLICY_CODES = {131047, 131026, 131051, 132000, 132001, 132005, 132012, 135000}


def _count_template_vars(text: str) -> int:
    if not text:
        return 0
    nums = {int(m) for m in re.findall(r"\{\{(\d+)\}\}", text)}
    return len(nums)


class MetaCloudAPISender(BaseSender):
    """Official Meta WhatsApp Cloud API sender implementing BaseSender."""

    def __init__(
        self,
        *,
        access_token: str,
        phone_number_id: str,
        waba_id: str,
        graph_api_version: str = "v27.0",
        timeout_seconds: int = 20,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._access_token = (access_token or "").strip()
        self.phone_number_id = (phone_number_id or "").strip()
        self.waba_id = (waba_id or "").strip()
        self.graph_api_version = (graph_api_version or "v27.0").strip().lstrip("/")
        self.timeout_seconds = timeout_seconds
        self._external_client = http_client
        self._cancelled = threading.Event()
        self._validated = False
        self._last_status: ConnectionStatus | None = None

    @property
    def mode(self) -> SendingMode:
        return SendingMode.META_API

    @property
    def base_url(self) -> str:
        return f"https://graph.facebook.com/{self.graph_api_version}"

    @property
    def is_validated(self) -> bool:
        return self._validated

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }

    def _require_config(self) -> None:
        missing = []
        if not self._access_token:
            missing.append("access_token")
        if not self.phone_number_id:
            missing.append("phone_number_id")
        if not self.waba_id:
            missing.append("waba_id")
        if not re.fullmatch(r"v\d+\.\d+", self.graph_api_version):
            raise ConfigurationError(
                f"Invalid Graph API version '{self.graph_api_version}'. Expected format like 'v27.0'."
            )
        if missing:
            raise ConfigurationError(
                f"Missing required Meta API configuration: {', '.join(missing)}."
            )

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self._require_config()
        url = f"{self.base_url}/{path.lstrip('/')}"
        client = self._external_client or httpx.Client(timeout=self.timeout_seconds)
        should_close = self._external_client is None
        try:
            response = client.request(
                method, url, headers=self._headers(), params=params, json=json_body
            )
        except httpx.TimeoutException as exc:
            raise MetaAPIError(
                f"Meta API request timed out after {self.timeout_seconds}s: {exc}",
                uncertain_outcome=(method.upper() == "POST"),
                error_code="TIMEOUT",
                retryable=False,
            ) from exc
        except httpx.RequestError as exc:
            raise MetaAPIError(
                f"Network error communicating with Meta API: {exc}",
                uncertain_outcome=(method.upper() == "POST"),
                error_code="NETWORK_ERROR",
                retryable=False,
            ) from exc
        finally:
            if should_close:
                client.close()

        try:
            payload = response.json()
        except ValueError:
            payload = {"raw_text": response.text[:500]}

        if response.status_code >= 400:
            err = payload.get("error", {}) if isinstance(payload, dict) else {}
            code = err.get("code")
            subcode = err.get("error_subcode")
            msg = err.get("message") or f"HTTP {response.status_code} from Meta Graph API."
            if response.status_code == 429 or code in _RATE_LIMIT_CODES:
                raise RateLimitError(
                    f"Meta messaging/rate limit reached (code={code}): {msg}",
                    uncertain_outcome=False,
                    error_code=str(code or response.status_code),
                    retryable=True,
                )
            raise MetaAPIError(
                f"Meta API error (code={code}, subcode={subcode}): {msg}",
                uncertain_outcome=(response.status_code >= 500 and method.upper() == "POST"),
                error_code=str(code or response.status_code),
                retryable=False,
            )

        return payload if isinstance(payload, dict) else {}

    def validate_connection(self) -> ConnectionStatus:
        """Validate token, Phone Number ID, and WABA access via read-only Graph API calls."""
        try:
            self._require_config()
            phone_data = self._request(
                "GET",
                self.phone_number_id,
                params={
                    "fields": "id,display_phone_number,verified_name,quality_rating,messaging_limit_tier"
                },
            )
            waba_data = self._request(
                "GET",
                self.waba_id,
                params={"fields": "id,name,currency,message_template_namespace"},
            )
            self._validated = True
            status = ConnectionStatus(
                mode=self.mode,
                connected=True,
                label="Meta Cloud API Validated",
                details={
                    "phone_number_id": phone_data.get("id", self.phone_number_id),
                    "display_phone_number": phone_data.get("display_phone_number", ""),
                    "verified_name": phone_data.get("verified_name", ""),
                    "quality_rating": phone_data.get("quality_rating", "UNKNOWN"),
                    "messaging_limit_tier": phone_data.get("messaging_limit_tier", "UNKNOWN"),
                    "waba_id": waba_data.get("id", self.waba_id),
                    "waba_name": waba_data.get("name", ""),
                    "currency": waba_data.get("currency", ""),
                    "graph_api_version": self.graph_api_version,
                },
            )
            self._last_status = status
            logger.info(
                "Meta Cloud API validated successfully for WABA %s (limit tier: %s)",
                self.waba_id,
                status.details.get("messaging_limit_tier"),
            )
            return status
        except (ConfigurationError, MetaAPIError) as exc:
            self._validated = False
            status = ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Validation Failed",
                error=str(exc),
            )
            self._last_status = status
            logger.warning("Meta Cloud API validation failed: %s", exc)
            return status

    def fetch_approved_templates(self, limit: int = 100) -> list[MetaTemplate]:
        """Retrieve APPROVED message templates from the WhatsApp Business Account."""
        data = self._request(
            "GET",
            f"{self.waba_id}/message_templates",
            params={
                "fields": "name,language,status,category,components",
                "limit": limit,
            },
        )
        templates: list[MetaTemplate] = []
        for item in data.get("data", []):
            if str(item.get("status", "")).upper() != "APPROVED":
                continue
            components = item.get("components", []) or []
            body_text = ""
            header_var_count = 0
            has_url_btn = False
            url_btn_dynamic = False
            for comp in components:
                ctype = str(comp.get("type", "")).upper()
                if ctype == "BODY":
                    body_text = str(comp.get("text", ""))
                elif ctype == "HEADER" and str(comp.get("format", "")).upper() == "TEXT":
                    header_var_count = _count_template_vars(str(comp.get("text", "")))
                elif ctype == "BUTTONS":
                    for btn in comp.get("buttons", []) or []:
                        if str(btn.get("type", "")).upper() == "URL":
                            has_url_btn = True
                            if "{{1}}" in str(btn.get("url", "")):
                                url_btn_dynamic = True
            templates.append(
                MetaTemplate(
                    name=str(item.get("name", "")),
                    language=str(item.get("language", "en")),
                    status=str(item.get("status", "")),
                    category=str(item.get("category", "UTILITY")),
                    components=components,
                    body_text=body_text,
                    body_variable_count=_count_template_vars(body_text),
                    header_variable_count=header_var_count,
                    has_url_button=has_url_btn,
                    url_button_dynamic=url_btn_dynamic,
                )
            )
        return templates

    def build_message_payload(self, request: SendRequest) -> dict[str, Any]:
        """Build a compliant Cloud API message payload enforcing template / 24h rules."""
        to_number = re.sub(r"[^\d]", "", request.recipient_number_e164)
        base: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_number,
        }

        if request.meta_template_name:
            components: list[dict[str, Any]] = []
            if request.meta_header_parameters:
                components.append(
                    {
                        "type": "header",
                        "parameters": [
                            {"type": "text", "text": str(p)}
                            for p in request.meta_header_parameters
                        ],
                    }
                )
            if request.meta_body_parameters:
                components.append(
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": str(p)}
                            for p in request.meta_body_parameters
                        ],
                    }
                )
            if request.meta_button_url_param:
                components.append(
                    {
                        "type": "button",
                        "sub_type": "url",
                        "index": "0",
                        "parameters": [
                            {"type": "text", "text": str(request.meta_button_url_param)}
                        ],
                    }
                )
            base["type"] = "template"
            template_obj: dict[str, Any] = {
                "name": request.meta_template_name,
                "language": {"code": request.meta_language or "en"},
            }
            if components:
                template_obj["components"] = components
            base["template"] = template_obj
            return base

        # Free-form text message is strictly restricted to an open 24-hour customer service window
        if not request.customer_service_window_open:
            raise MetaAPIError(
                "Outside the 24-hour customer service window, Meta requires an approved message template.",
                error_code="WINDOW_CLOSED",
                retryable=False,
            )
        base["type"] = "text"
        base["text"] = {"preview_url": True, "body": request.message_text}
        return base

    def send_message(self, request: SendRequest) -> SendResult:
        if self._cancelled.is_set():
            return SendResult(
                status=MessageStatus.SKIPPED,
                evidence="campaign_cancelled",
                failure_reason="Sending cancelled by user.",
            )
        if not self._validated:
            return SendResult(
                status=MessageStatus.SKIPPED,
                evidence="meta_not_validated",
                failure_reason="Meta Cloud API sending is disabled until configuration is validated.",
            )
        if not request.opt_in_verified:
            return SendResult(
                status=MessageStatus.SKIPPED,
                evidence="opt_in_missing",
                failure_reason="Recipient opt-in has not been verified.",
            )
        if (
            request.category == MessageCategory.SERVICE
            and not request.customer_service_window_open
            and not request.meta_template_name
        ):
            return SendResult(
                status=MessageStatus.SKIPPED,
                evidence="service_window_closed",
                failure_reason="Service messages require an open 24-hour customer service window.",
            )

        try:
            payload = self.build_message_payload(request)
            response_data = self._request(
                "POST", f"{self.phone_number_id}/messages", json_body=payload
            )
            messages = response_data.get("messages", [])
            wamid = messages[0].get("id") if messages else None
            msg_status = messages[0].get("message_status", "") if messages else ""
            if msg_status == "held_for_quality_assessment":
                logger.info(
                    "Meta message held for quality assessment (pacing) for %s",
                    mask_phone_number(request.recipient_number_e164),
                )
                return SendResult(
                    status=MessageStatus.SUBMITTED,
                    provider_message_id=wamid,
                    evidence="meta_api_held_for_quality_assessment",
                    raw_response_summary={"message_status": msg_status, "id": wamid},
                )
            logger.info(
                "Meta message submitted for %s (id=%s)",
                mask_phone_number(request.recipient_number_e164),
                wamid,
            )
            return SendResult(
                status=MessageStatus.SUBMITTED,
                provider_message_id=wamid,
                evidence="meta_api_accepted",
                raw_response_summary={"id": wamid, "message_status": msg_status or "accepted"},
            )
        except RateLimitError as exc:
            return SendResult(
                status=MessageStatus.FAILED,
                evidence="meta_rate_limit",
                failure_reason=str(exc),
                error_code=exc.error_code,
                uncertain_outcome=False,
            )
        except MetaAPIError as exc:
            status = MessageStatus.UNVERIFIED if exc.uncertain_outcome else MessageStatus.FAILED
            return SendResult(
                status=status,
                evidence="meta_api_uncertain" if exc.uncertain_outcome else "meta_api_error",
                failure_reason=str(exc),
                error_code=exc.error_code,
                uncertain_outcome=exc.uncertain_outcome,
            )

    def cancel(self) -> None:
        self._cancelled.set()

    def reset_cancel(self) -> None:
        self._cancelled.clear()

    def logout(self) -> None:
        """Clear in-memory validation state and access token reference."""
        self._access_token = ""
        self._validated = False
        self._last_status = None
