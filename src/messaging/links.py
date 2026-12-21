"""WhatsApp group & channel invitation link validation."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from src.core.models import LinkValidationResult

_GROUP_PATH_RE = re.compile(r"^/[A-Za-z0-9_-]{10,48}/?$")
_CHANNEL_PATH_RE = re.compile(r"^/channel/[A-Za-z0-9_-]{10,64}/?$")


def validate_whatsapp_link(raw_url: str | None) -> LinkValidationResult:
    """Validate whether a URL matches supported WhatsApp group or channel invite formats.

    Strictly distinguishes syntax/format validation from confirmation that the link
    is live, active, or unrestricted on WhatsApp's servers.
    """
    url = (raw_url or "").strip()
    if not url:
        return LinkValidationResult(
            url="",
            is_valid_format=False,
            link_type=None,
            reason="No URL provided.",
        )

    try:
        parsed = urlparse(url)
    except ValueError as exc:
        return LinkValidationResult(
            url=url,
            is_valid_format=False,
            link_type=None,
            reason=f"Malformed URL: {exc}",
        )

    if parsed.scheme.lower() != "https":
        return LinkValidationResult(
            url=url,
            is_valid_format=False,
            link_type=None,
            reason="WhatsApp invite links must use https://.",
        )

    host = parsed.netloc.lower()
    if host == "chat.whatsapp.com":
        if _GROUP_PATH_RE.match(parsed.path):
            return LinkValidationResult(
                url=url,
                is_valid_format=True,
                link_type="group",
                reason="Valid WhatsApp group invite link format.",
            )
        return LinkValidationResult(
            url=url,
            is_valid_format=False,
            link_type=None,
            reason="Group invite URL must match https://chat.whatsapp.com/<invite_code>.",
        )

    if host in ("whatsapp.com", "www.whatsapp.com"):
        if _CHANNEL_PATH_RE.match(parsed.path):
            return LinkValidationResult(
                url=url,
                is_valid_format=True,
                link_type="channel",
                reason="Valid WhatsApp channel link format.",
            )
        return LinkValidationResult(
            url=url,
            is_valid_format=False,
            link_type=None,
            reason="Channel URL must match https://whatsapp.com/channel/<channel_id>.",
        )

    return LinkValidationResult(
        url=url,
        is_valid_format=False,
        link_type=None,
        reason=(
            f"Unsupported host '{host}'. Only https://chat.whatsapp.com/... "
            "and https://whatsapp.com/channel/... are accepted."
        ),
    )
