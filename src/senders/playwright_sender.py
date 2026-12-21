"""Mode B: Thread-safe, persistent Playwright + Chromium WhatsApp Web sender.

ARCHITECTURE NOTE (Fix for Streamlit cross-thread 'Playwright connection closed'):
- Playwright's synchronous API is strictly thread-affine (greenlet-bound to the thread
  that started sync_playwright()).
- Streamlit executes each rerun/navigation/button click on a thread from its server
  pool. Sharing a sync Playwright Page/BrowserContext directly across reruns causes
  'Playwright connection closed' and greenlet errors.
- Solution: A process-wide dedicated worker thread (_PlaywrightWorker) owns the
  Playwright instance, persistent Chromium BrowserContext, and WhatsApp Page for
  their entire lifecycle. All UI calls submit commands through a thread-safe queue
  and wait on a Future. Navigating between pages never closes, recreates, or
  disconnects Chromium.

COMPLIANCE:
- Unofficial browser automation. May break when WhatsApp Web updates or result in
  account restrictions.
- Contains NO anti-detection, NO ban bypass, NO stealth plugins, and NO unsolicited
  messaging features.
- Requires explicit QR login and consenting test recipients.
- Works completely independently without Meta API credentials.
"""

from __future__ import annotations

import os
import queue
import re
import shutil
import threading
import time
from concurrent.futures import Future, TimeoutError as FutureTimeoutError
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from src.core.exceptions import PlaywrightSessionError
from src.core.logging_setup import get_logger
from src.core.models import (
    ConnectionStatus,
    MessageStatus,
    SendingMode,
    SendRequest,
    SendResult,
)
from src.core.security import mask_phone_number
from src.senders.base import BaseSender

logger = get_logger("playwright_sender")

WHATSAPP_WEB_URL = "https://web.whatsapp.com"
_LOGGED_IN_SELECTORS = (
    "#pane-side",
    'div[aria-label="Chat list"]',
    'div[data-testid="chat-list"]',
)
_QR_SELECTORS = (
    'canvas[aria-label*="Scan" i]',
    'div[data-testid="qrcode"]',
    'canvas[aria-label*="QR" i]',
)
_COMPOSE_SELECTORS = (
    'footer div[contenteditable="true"][role="textbox"]',
    'div[aria-label="Type a message"][contenteditable="true"]',
    'div[data-testid="conversation-compose-box-input"]',
)
_SEND_BUTTON_SELECTORS = (
    'button[aria-label="Send"]',
    'span[data-icon="send"]',
    'button[data-testid="compose-btn-send"]',
)
_OUTGOING_MSG_SELECTORS = (
    "div.message-out",
    'div[data-id^="true_"]',
    '[class*="message-out"]',
)

# Process-wide singleton registry keyed by resolved session directory path.
_REGISTRY_LOCK = threading.Lock()
_SENDER_REGISTRY: dict[str, "PlaywrightWhatsAppSender"] = {}


def build_whatsapp_web_send_url(e164_number: str, message_text: str) -> str:
    """Construct the official web.whatsapp.com prefilled send URL for a normalized number."""
    digits = re.sub(r"\D", "", e164_number)
    encoded_text = quote(message_text, safe="")
    return f"{WHATSAPP_WEB_URL}/send?phone={digits}&text={encoded_text}"


def _restrict_session_dir_permissions(session_dir: Path) -> None:
    try:
        os.chmod(session_dir, 0o700)
    except OSError:
        pass


def _is_connection_closed_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        marker in msg
        for marker in (
            "connection closed",
            "target closed",
            "browser has been closed",
            "page has been closed",
            "context has been closed",
            "cannot switch to a different thread",
            "greenlet",
        )
    )


def _normalize_text(text: str | None) -> str:
    """Strip zero-width characters, NBSP, and collapse whitespace for resilient comparison."""
    if not text:
        return ""
    cleaned = re.sub(r"[\u200b\u200c\u200d\ufeff\xa0]", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _extract_status_from_bubble(bubble: Any) -> str | None:
    """Inspect WhatsApp Web's own outgoing bubble status icon/aria-label.

    Returns one of: 'read', 'delivered', 'sent', 'pending', or None.
    Never infers 'delivered' merely because text appeared in chat.
    """
    # 1. Explicit aria-label on span/svg/div status elements
    for attr_sel in ("span[aria-label]", "svg[aria-label]", "div[aria-label]"):
        try:
            nodes = bubble.locator(attr_sel)
            count = nodes.count()
            for idx in range(count - 1, -1, -1):
                label = _normalize_text(nodes.nth(idx).get_attribute("aria-label"))
                if not label:
                    continue
                if "read" in label:
                    return "read"
                if "delivered" in label:
                    return "delivered"
                if "sent" in label:
                    return "sent"
                if "pending" in label or "sending" in label or "clock" in label:
                    return "pending"
        except Exception:
            continue

    # 2. Modern & classic WhatsApp Web data-icon attributes
    icon_checks = (
        ("read", ('[data-icon="msg-dblcheck-ack"]',)),
        (
            "delivered",
            (
                '[data-icon="msg-dblcheck"]',
                '[data-icon="status-dblcheck"]',
                '[data-icon*="check-double"]',
            ),
        ),
        (
            "sent",
            (
                '[data-icon="msg-check"]',
                '[data-icon="status-check"]',
            ),
        ),
        (
            "pending",
            (
                '[data-icon="msg-time"]',
                '[data-icon="status-time"]',
            ),
        ),
    )
    for status_name, sels in icon_checks:
        for sel in sels:
            try:
                if bubble.locator(sel).count() > 0:
                    return status_name
            except Exception:
                continue

    return None


class _PlaywrightWorker:
    """Single dedicated owner thread for all sync Playwright browser operations."""

    def __init__(self) -> None:
        self._queue: queue.Queue[tuple[Callable[[], Any], Future[Any]] | None] = queue.Queue()
        self._thread: threading.Thread | None = None
        self._start_lock = threading.Lock()

    def _ensure_started(self) -> None:
        with self._start_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(
                target=self._run_loop,
                name="PlaywrightWhatsAppWorker",
                daemon=True,
            )
            self._thread.start()

    def _run_loop(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                break
            fn, future = item
            if future.cancelled():
                continue
            try:
                result = fn()
            except Exception as exc:
                if not future.done():
                    future.set_exception(exc)
            else:
                if not future.done():
                    future.set_result(result)

    def call(self, fn: Callable[[], Any], timeout: float) -> Any:
        self._ensure_started()
        future: Future[Any] = Future()
        self._queue.put((fn, future))
        return future.result(timeout=timeout)

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()


class PlaywrightWhatsAppSender(BaseSender):
    """Persistent Playwright Chromium WhatsApp Web sender implementing BaseSender."""

    def __init__(
        self,
        *,
        session_dir: Path,
        headless: bool = False,
        slow_mo_ms: int = 0,
        login_timeout_seconds: int = 120,
        action_timeout_seconds: int = 30,
        per_message_delay_seconds: float = 3.0,
    ) -> None:
        self.session_dir = session_dir.resolve()
        self.headless = headless
        self.slow_mo_ms = slow_mo_ms
        self.login_timeout_seconds = login_timeout_seconds
        self.action_timeout_seconds = action_timeout_seconds
        self.per_message_delay_seconds = max(1.0, float(per_message_delay_seconds))

        # Owned strictly by self._worker thread:
        self._playwright: Any = None
        self._context: Any = None
        self._page: Any = None

        self._worker = _PlaywrightWorker()
        self._cancelled = threading.Event()
        self._op_lock = threading.Lock()
        self._last_status: ConnectionStatus | None = None

    @property
    def mode(self) -> SendingMode:
        return SendingMode.PLAYWRIGHT_WEB

    def has_saved_session(self) -> bool:
        return self.session_dir.exists() and any(self.session_dir.iterdir())

    def _is_page_alive_on_worker(self) -> bool:
        """Must ONLY be called on self._worker thread."""
        if self._context is None or self._page is None:
            return False
        try:
            if self._page.is_closed():
                return False
            # Lightweight evaluate confirming real Playwright CDP control is active
            self._page.evaluate("() => document.readyState")
            return True
        except Exception:
            return False

    def _cleanup_handles_on_worker(self) -> None:
        """Must ONLY be called on self._worker thread."""
        try:
            if self._context is not None:
                self._context.close()
        except Exception:
            pass
        try:
            if self._playwright is not None:
                self._playwright.stop()
        except Exception:
            pass
        self._context = None
        self._page = None
        self._playwright = None

    def _ensure_browser_on_worker(self) -> Any:
        """Reuse live Chromium handle if active; otherwise launch persistent context.

        Must ONLY be called on self._worker thread.
        """
        if self._is_page_alive_on_worker():
            return self._page

        # Clean up stale/closed handles before launching cleanly
        self._cleanup_handles_on_worker()

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise PlaywrightSessionError(
                "Playwright is not installed. Run 'pip install playwright' and 'playwright install chromium'."
            ) from exc

        self.session_dir.mkdir(parents=True, exist_ok=True)
        _restrict_session_dir_permissions(self.session_dir)

        try:
            self._playwright = sync_playwright().start()
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.session_dir),
                headless=self.headless,
                slow_mo=self.slow_mo_ms,
                args=[
                    "--disable-dev-shm-usage",
                ],
            )
            # Clear dead handle references automatically if user manually closes the window
            self._context.on("close", self._on_context_closed)

            pages = self._context.pages
            self._page = pages[0] if pages else self._context.new_page()
            self._page.set_default_timeout(self.action_timeout_seconds * 1000)
            return self._page
        except Exception as exc:
            self._cleanup_handles_on_worker()
            err_text = str(exc)
            if "Singleton" in err_text or "ProcessSingleton" in err_text or "profile" in err_text.lower():
                raise PlaywrightSessionError(
                    "Chromium profile is locked by another running browser instance. "
                    "Close the existing Chromium window using this profile and retry."
                ) from exc
            raise PlaywrightSessionError(err_text) from exc

    def _on_context_closed(self, _ctx: Any = None) -> None:
        self._page = None
        self._context = None
        logger.info("Playwright Chromium context closed.")

    def _any_selector_visible(self, page: Any, selectors: tuple[str, ...], timeout_ms: int = 400) -> bool:
        for sel in selectors:
            try:
                loc = page.locator(sel).first
                if loc.is_visible(timeout=timeout_ms):
                    return True
            except Exception:
                continue
        return False

    def _check_live_status_on_worker(self) -> ConnectionStatus:
        """Read-only live check against active Chromium handle — NEVER launches or closes Chromium."""
        saved = self.has_saved_session()
        if not self._is_page_alive_on_worker():
            # Ensure stale references are cleared
            self._page = None
            self._context = None
            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Saved Session — Browser Closed" if saved else "Not Logged In",
                details={
                    "browser_running": False,
                    "playwright_control_active": False,
                    "authenticated": False,
                    "qr_required": not saved,
                    "session_saved": saved,
                    "session_dir": str(self.session_dir),
                },
            )

        page = self._page
        try:
            url = (page.url or "").lower()
            if "web.whatsapp.com" not in url:
                return ConnectionStatus(
                    mode=self.mode,
                    connected=False,
                    label="Browser Open — Not on WhatsApp Web",
                    details={
                        "browser_running": True,
                        "playwright_control_active": True,
                        "authenticated": False,
                        "qr_required": False,
                        "session_saved": saved,
                        "current_url": page.url,
                    },
                    error="Navigate or launch WhatsApp Web to verify authentication.",
                )
            if self._any_selector_visible(page, _LOGGED_IN_SELECTORS, timeout_ms=500):
                return ConnectionStatus(
                    mode=self.mode,
                    connected=True,
                    label="WhatsApp Connected",
                    details={
                        "browser_running": True,
                        "playwright_control_active": True,
                        "authenticated": True,
                        "qr_required": False,
                        "session_saved": True,
                        "session_dir": str(self.session_dir),
                    },
                )
            if self._any_selector_visible(page, _QR_SELECTORS, timeout_ms=500):
                return ConnectionStatus(
                    mode=self.mode,
                    connected=False,
                    label="Session Expired — QR Required",
                    details={
                        "browser_running": True,
                        "playwright_control_active": True,
                        "authenticated": False,
                        "qr_required": True,
                        "session_saved": saved,
                    },
                    error="WhatsApp Web is showing the QR login screen.",
                )
            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Waiting for WhatsApp Web Load",
                details={
                    "browser_running": True,
                    "playwright_control_active": True,
                    "authenticated": False,
                    "qr_required": False,
                    "session_saved": saved,
                },
            )
        except Exception as exc:
            if _is_connection_closed_error(exc):
                self._cleanup_handles_on_worker()
            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Session Check Failed",
                details={
                    "browser_running": False,
                    "playwright_control_active": False,
                    "authenticated": False,
                    "qr_required": False,
                    "session_saved": saved,
                },
                error=str(exc),
            )

    def _start_qr_login_on_worker(self) -> ConnectionStatus:
        try:
            page = self._ensure_browser_on_worker()
            # Reuse current WhatsApp tab if already open and authenticated!
            if "web.whatsapp.com" in (page.url or "").lower():
                if self._any_selector_visible(page, _LOGGED_IN_SELECTORS, timeout_ms=600):
                    logger.info("Reused already-authenticated WhatsApp Web session.")
                    return self._check_live_status_on_worker()
            else:
                page.goto(WHATSAPP_WEB_URL, wait_until="domcontentloaded")

            deadline = time.monotonic() + self.login_timeout_seconds
            while time.monotonic() < deadline:
                if self._cancelled.is_set():
                    return ConnectionStatus(
                        mode=self.mode,
                        connected=False,
                        label="Login Cancelled",
                        error="QR login cancelled by user.",
                    )
                if not self._is_page_alive_on_worker():
                    return ConnectionStatus(
                        mode=self.mode,
                        connected=False,
                        label="Browser Closed",
                        error="Chromium window was closed before authentication completed.",
                    )
                if self._any_selector_visible(page, _LOGGED_IN_SELECTORS, timeout_ms=500):
                    logger.info("WhatsApp Web session authenticated.")
                    return ConnectionStatus(
                        mode=self.mode,
                        connected=True,
                        label="WhatsApp Connected",
                        details={
                            "browser_running": True,
                            "playwright_control_active": True,
                            "authenticated": True,
                            "qr_required": False,
                            "session_saved": True,
                            "session_dir": str(self.session_dir),
                            "headless": self.headless,
                        },
                    )
                time.sleep(0.8)

            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Login Timed Out",
                error=f"Authentication was not completed within {self.login_timeout_seconds}s.",
            )
        except Exception as exc:
            logger.warning("Playwright QR login error: %s", exc)
            if _is_connection_closed_error(exc):
                self._cleanup_handles_on_worker()
            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Browser Error",
                error=str(exc),
            )

    def _restore_session_on_worker(self, wait_seconds: int = 25) -> ConnectionStatus:
        """Open Chromium using the saved local profile and verify live WhatsApp authentication."""
        if not self.has_saved_session():
            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="No Saved Session",
                error="No saved WhatsApp Web session found. Launch QR Login instead.",
            )
        try:
            page = self._ensure_browser_on_worker()
            if "web.whatsapp.com" not in (page.url or "").lower():
                page.goto(WHATSAPP_WEB_URL, wait_until="domcontentloaded")
            deadline = time.monotonic() + wait_seconds
            while time.monotonic() < deadline:
                if self._cancelled.is_set():
                    return ConnectionStatus(
                        mode=self.mode,
                        connected=False,
                        label="Restore Cancelled",
                        error="Session restore cancelled by user.",
                    )
                if not self._is_page_alive_on_worker():
                    return ConnectionStatus(
                        mode=self.mode,
                        connected=False,
                        label="Browser Closed",
                        error="Chromium window was closed during session restore.",
                    )
                if self._any_selector_visible(page, _LOGGED_IN_SELECTORS, timeout_ms=500):
                    logger.info("Restored saved WhatsApp Web session successfully.")
                    return self._check_live_status_on_worker()
                if self._any_selector_visible(page, _QR_SELECTORS, timeout_ms=500):
                    return ConnectionStatus(
                        mode=self.mode,
                        connected=False,
                        label="Session Expired — QR Required",
                        details={
                            "browser_running": True,
                            "playwright_control_active": True,
                            "authenticated": False,
                            "qr_required": True,
                            "session_saved": True,
                        },
                        error="Saved session expired. Please scan the QR code in Chromium.",
                    )
                time.sleep(0.8)
            return self._check_live_status_on_worker()
        except Exception as exc:
            logger.warning("Playwright restore session error: %s", exc)
            return ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Restore Failed",
                error=str(exc),
            )

    def _send_message_on_worker(self, request: SendRequest) -> SendResult:
        masked = mask_phone_number(request.recipient_number_e164)
        submit_attempted = False

        # Pre-send verification: browser alive, Playwright control active, auth valid
        live = self._check_live_status_on_worker()
        if not live.connected:
            return SendResult(
                status=MessageStatus.FAILED,
                evidence="browser_disconnected",
                failure_reason=live.error or f"WhatsApp Web is not connected ({live.label}). Reconnect before sending.",
                error_code="DISCONNECTED",
                uncertain_outcome=False,
            )

        page = self._page
        try:
            # Record outgoing bubble count before navigating to target chat
            send_url = build_whatsapp_web_send_url(
                request.recipient_number_e164, request.message_text
            )
            page.goto(send_url, wait_until="domcontentloaded")

            deadline = time.monotonic() + self.action_timeout_seconds
            compose_locator = None
            while time.monotonic() < deadline:
                if self._cancelled.is_set():
                    return SendResult(
                        status=MessageStatus.SKIPPED,
                        evidence="campaign_cancelled",
                        failure_reason="Cancelled before submitting message.",
                    )
                if not self._is_page_alive_on_worker():
                    return SendResult(
                        status=MessageStatus.FAILED,
                        evidence="browser_closed_before_submit",
                        failure_reason="Chromium closed before message submission.",
                        error_code="BROWSER_CLOSED",
                        uncertain_outcome=False,
                    )
                if self._any_selector_visible(page, _QR_SELECTORS, timeout_ms=250):
                    return SendResult(
                        status=MessageStatus.FAILED,
                        evidence="session_expired",
                        failure_reason="WhatsApp Web session expired before sending. Please scan the QR code again.",
                        error_code="SESSION_EXPIRED",
                        uncertain_outcome=False,
                    )
                try:
                    invalid_dialog = page.locator("text=/phone number shared via url is invalid/i")
                    if invalid_dialog.first.is_visible(timeout=200):
                        return SendResult(
                            status=MessageStatus.FAILED,
                            evidence="whatsapp_web_invalid_number",
                            failure_reason="WhatsApp Web reported this phone number is invalid / not on WhatsApp.",
                            error_code="INVALID_NUMBER",
                            uncertain_outcome=False,
                        )
                except Exception:
                    pass

                for sel in _COMPOSE_SELECTORS:
                    try:
                        loc = page.locator(sel).first
                        if loc.is_visible(timeout=250):
                            compose_locator = loc
                            break
                    except Exception:
                        continue
                if compose_locator is not None:
                    break
                time.sleep(0.5)

            if compose_locator is None:
                return SendResult(
                    status=MessageStatus.FAILED,
                    evidence="compose_box_not_found",
                    failure_reason="Could not locate WhatsApp Web message input box before timeout.",
                    error_code="UI_TIMEOUT",
                    uncertain_outcome=False,
                )

            # Snapshot PER-SELECTOR outgoing counts and existing data-ids right before pressing send
            # (fixes cross-selector max() collision and virtualized chat history miscounts)
            before_counts: dict[str, int] = {}
            before_data_ids: set[str] = set()
            for osel in _OUTGOING_MSG_SELECTORS:
                try:
                    loc = page.locator(osel)
                    cnt = loc.count()
                    before_counts[osel] = cnt
                    # Capture up to last 10 outgoing data-ids to identify newly appended bubble
                    for idx in range(max(0, cnt - 10), cnt):
                        try:
                            did = loc.nth(idx).get_attribute("data-id")
                            if did:
                                before_data_ids.add(did)
                        except Exception:
                            continue
                except Exception:
                    before_counts[osel] = 0

            # Submit! From this point onward any exception has an uncertain outcome.
            submit_attempted = True
            compose_locator.focus()
            compose_locator.press("Enter")

            # Fallback click on visible Send icon/button if compose box still contains real text
            time.sleep(0.7)
            try:
                remaining_text = _normalize_text(compose_locator.inner_text(timeout=500))
            except Exception:
                remaining_text = ""
            if remaining_text:
                for bsel in _SEND_BUTTON_SELECTORS:
                    try:
                        btn = page.locator(bsel).first
                        if btn.is_visible(timeout=300):
                            btn.click()
                            break
                    except Exception:
                        continue

            # Poll up to 12s to verify the newly sent outgoing bubble AND WhatsApp's real check indicator.
            # Never marks Delivered merely because text appeared in chat.
            first_line = request.message_text.strip().splitlines()[0] if request.message_text.strip() else ""
            snippet = _normalize_text(first_line)[:28].strip()
            bubble_verified = False
            wa_indicator: str | None = None
            verify_deadline = time.monotonic() + 12.0

            while time.monotonic() < verify_deadline:
                matched_bubble = None
                for osel in _OUTGOING_MSG_SELECTORS:
                    try:
                        loc = page.locator(osel)
                        cnt = loc.count()
                        if cnt == 0:
                            continue
                        # Check the last 3 outgoing bubbles from newest to oldest
                        for idx in range(cnt - 1, max(-1, cnt - 4), -1):
                            candidate = loc.nth(idx)
                            try:
                                did = candidate.get_attribute("data-id")
                            except Exception:
                                did = None
                            is_new_id = bool(did and did not in before_data_ids)
                            is_count_up = cnt > before_counts.get(osel, 0) and idx == cnt - 1
                            try:
                                btext = _normalize_text(candidate.inner_text(timeout=400))
                            except Exception:
                                btext = ""
                            text_matches = bool(snippet and snippet in btext)
                            if (is_new_id and (text_matches or not snippet)) or (is_count_up and (text_matches or not snippet)):
                                matched_bubble = candidate
                                break
                            # Fallback if virtualized scrolling kept count unchanged
                            if text_matches and did and did not in before_data_ids:
                                matched_bubble = candidate
                                break
                        if matched_bubble is not None:
                            break
                    except Exception:
                        continue

                if matched_bubble is not None:
                    bubble_verified = True
                    ind = _extract_status_from_bubble(matched_bubble)
                    if ind:
                        wa_indicator = ind
                    if wa_indicator in ("read", "delivered", "sent"):
                        break
                time.sleep(0.6)

            time.sleep(self.per_message_delay_seconds)

            if wa_indicator == "read":
                logger.info("WhatsApp Web message verified READ for %s", masked)
                return SendResult(
                    status=MessageStatus.READ,
                    evidence="whatsapp_web_indicator:read",
                )
            if wa_indicator == "delivered":
                logger.info("WhatsApp Web message verified DELIVERED for %s", masked)
                return SendResult(
                    status=MessageStatus.DELIVERED,
                    evidence="whatsapp_web_indicator:delivered",
                )
            if wa_indicator == "sent":
                logger.info("WhatsApp Web message verified SENT for %s", masked)
                return SendResult(
                    status=MessageStatus.SENT,
                    evidence="whatsapp_web_indicator:sent",
                )
            if bubble_verified:
                logger.info("WhatsApp Web message bubble seen (status pending/unconfirmed) for %s", masked)
                return SendResult(
                    status=MessageStatus.UNVERIFIED,
                    evidence=f"whatsapp_web_bubble_seen:{wa_indicator or 'no_indicator'}",
                    failure_reason="Message appeared in chat, but WhatsApp sent/delivered check indicator was not confirmed yet.",
                    uncertain_outcome=True,
                )

            # Check whether real (non-zero-width) unsent text genuinely remains in composer
            try:
                still_in_box = _normalize_text(compose_locator.inner_text(timeout=500))
            except Exception:
                still_in_box = ""
            if still_in_box and (not snippet or snippet in still_in_box):
                return SendResult(
                    status=MessageStatus.FAILED,
                    evidence="submit_not_confirmed_text_remains",
                    failure_reason="Message text remained in the composer after pressing Send.",
                    error_code="NOT_SENT",
                    uncertain_outcome=False,
                )

            return SendResult(
                status=MessageStatus.UNVERIFIED,
                evidence="playwright_submit_unconfirmed",
                failure_reason="Send was triggered, but outgoing message confirmation could not be verified.",
                uncertain_outcome=True,
            )
        except Exception as exc:
            logger.warning("Playwright send error for %s: %s", masked, exc)
            if _is_connection_closed_error(exc):
                self._cleanup_handles_on_worker()
            return SendResult(
                status=MessageStatus.UNVERIFIED if submit_attempted else MessageStatus.FAILED,
                evidence=(
                    "playwright_exception_after_submit"
                    if submit_attempted
                    else "playwright_exception_before_submit"
                ),
                failure_reason=str(exc),
                error_code=None if submit_attempted else "BROWSER_ERROR",
                uncertain_outcome=submit_attempted,
            )

    def _close_browser_on_worker(self) -> None:
        self._cleanup_handles_on_worker()

    # ------------------------------------------------------------------
    # Public thread-safe API called from any Streamlit rerun thread
    # ------------------------------------------------------------------
    def start_qr_login(self) -> ConnectionStatus:
        """Open Chromium to WhatsApp Web and wait for QR scan (runs on dedicated worker thread)."""
        self._cancelled.clear()
        with self._op_lock:
            try:
                status = self._worker.call(
                    self._start_qr_login_on_worker,
                    timeout=self.login_timeout_seconds + 45,
                )
            except FutureTimeoutError:
                status = ConnectionStatus(
                    mode=self.mode,
                    connected=False,
                    label="Login Timed Out",
                    error="Playwright worker timed out while waiting for QR login.",
                )
            self._last_status = status
            return status

    def restore_saved_session(self, wait_seconds: int = 25) -> ConnectionStatus:
        """Reopen Chromium with the saved profile and verify live WhatsApp authentication."""
        self._cancelled.clear()
        with self._op_lock:
            try:
                status = self._worker.call(
                    lambda: self._restore_session_on_worker(wait_seconds=wait_seconds),
                    timeout=wait_seconds + 30,
                )
            except FutureTimeoutError:
                status = ConnectionStatus(
                    mode=self.mode,
                    connected=False,
                    label="Restore Timed Out",
                    error="Timed out waiting for saved session to load.",
                )
            self._last_status = status
            return status

    def validate_connection(self) -> ConnectionStatus:
        """Check live browser control & WhatsApp authentication WITHOUT launching or closing Chromium."""
        if not self._worker.is_running() and not self.has_saved_session():
            status = ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Not Logged In",
                details={
                    "browser_running": False,
                    "playwright_control_active": False,
                    "authenticated": False,
                    "qr_required": True,
                    "session_saved": False,
                },
            )
            self._last_status = status
            return status
        if not self._worker.is_running():
            status = ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Saved Session — Browser Closed",
                details={
                    "browser_running": False,
                    "playwright_control_active": False,
                    "authenticated": False,
                    "qr_required": False,
                    "session_saved": True,
                    "session_dir": str(self.session_dir),
                },
            )
            self._last_status = status
            return status

        # Avoid blocking UI if a long login/send operation currently holds the lock
        acquired = self._op_lock.acquire(timeout=1.5)
        if not acquired:
            return self._last_status or ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Browser Busy",
                details={
                    "browser_running": True,
                    "playwright_control_active": True,
                    "authenticated": False,
                    "session_saved": self.has_saved_session(),
                },
            )
        try:
            status = self._worker.call(self._check_live_status_on_worker, timeout=10.0)
        except Exception as exc:
            status = ConnectionStatus(
                mode=self.mode,
                connected=False,
                label="Session Check Failed",
                details={
                    "browser_running": False,
                    "playwright_control_active": False,
                    "authenticated": False,
                    "session_saved": self.has_saved_session(),
                },
                error=str(exc),
            )
        finally:
            self._op_lock.release()
        self._last_status = status
        return status

    def send_message(self, request: SendRequest) -> SendResult:
        """Submit a real message to an explicitly consenting recipient via the live worker thread."""
        if self._cancelled.is_set():
            return SendResult(
                status=MessageStatus.SKIPPED,
                evidence="campaign_cancelled",
                failure_reason="Sending cancelled by user.",
            )
        if not request.opt_in_verified:
            return SendResult(
                status=MessageStatus.SKIPPED,
                evidence="opt_in_missing",
                failure_reason="Recipient consent/opt-in has not been verified.",
            )
        if not (request.message_text or "").strip():
            return SendResult(
                status=MessageStatus.FAILED,
                evidence="empty_message",
                failure_reason="Message content is empty.",
                error_code="EMPTY_MESSAGE",
                uncertain_outcome=False,
            )

        with self._op_lock:
            try:
                return self._worker.call(
                    lambda: self._send_message_on_worker(request),
                    timeout=self.action_timeout_seconds + 30 + self.per_message_delay_seconds,
                )
            except FutureTimeoutError:
                return SendResult(
                    status=MessageStatus.UNVERIFIED,
                    evidence="playwright_worker_timeout",
                    failure_reason="Playwright worker timed out during message submission.",
                    uncertain_outcome=True,
                )

    def cancel(self) -> None:
        self._cancelled.set()

    def reset_cancel(self) -> None:
        self._cancelled.clear()

    def close_browser(self) -> None:
        if not self._worker.is_running():
            return
        with self._op_lock:
            try:
                self._worker.call(self._close_browser_on_worker, timeout=15.0)
            except Exception:
                pass
        self._last_status = ConnectionStatus(
            mode=self.mode,
            connected=False,
            label="Saved Session — Browser Closed" if self.has_saved_session() else "Not Logged In",
            details={"session_saved": self.has_saved_session()},
        )

    def logout(self) -> None:
        """Close Chromium safely on the worker thread and wipe local session directory."""
        self.close_browser()
        if self.session_dir.exists():
            shutil.rmtree(self.session_dir, ignore_errors=True)
            logger.info("Cleared local Playwright WhatsApp Web session directory.")
        self._last_status = ConnectionStatus(
            mode=self.mode,
            connected=False,
            label="Logged Out",
            details={"session_saved": False},
        )


def get_persistent_playwright_sender(
    *,
    session_dir: Path,
    headless: bool = False,
    slow_mo_ms: int = 0,
    login_timeout_seconds: int = 120,
    action_timeout_seconds: int = 30,
    per_message_delay_seconds: float = 3.0,
) -> PlaywrightWhatsAppSender:
    """Return the process-wide singleton PlaywrightWhatsAppSender for session_dir.

    Ensures Streamlit reruns, page switches, and multiple tabs all share ONE live
    dedicated Playwright worker thread and Chromium persistent context — never
    duplicating browsers or triggering profile lock conflicts.
    """
    key = str(session_dir.resolve())
    with _REGISTRY_LOCK:
        existing = _SENDER_REGISTRY.get(key)
        if existing is not None:
            # Refresh tunable delays/timeouts without recreating browser handles
            existing.headless = headless
            existing.slow_mo_ms = slow_mo_ms
            existing.login_timeout_seconds = login_timeout_seconds
            existing.action_timeout_seconds = action_timeout_seconds
            existing.per_message_delay_seconds = max(1.0, float(per_message_delay_seconds))
            return existing
        sender = PlaywrightWhatsAppSender(
            session_dir=session_dir,
            headless=headless,
            slow_mo_ms=slow_mo_ms,
            login_timeout_seconds=login_timeout_seconds,
            action_timeout_seconds=action_timeout_seconds,
            per_message_delay_seconds=per_message_delay_seconds,
        )
        _SENDER_REGISTRY[key] = sender
        return sender
