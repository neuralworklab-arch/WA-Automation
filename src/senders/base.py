"""Common sender interface shared by Mode A (Meta Cloud API) and Mode B (Playwright Web)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.core.models import ConnectionStatus, SendingMode, SendRequest, SendResult


class BaseSender(ABC):
    """Abstract contract for dual-mode WhatsApp message senders."""

    @property
    @abstractmethod
    def mode(self) -> SendingMode:
        """Return the sending mode enum identifier."""

    @abstractmethod
    def validate_connection(self) -> ConnectionStatus:
        """Verify live readiness of the sending channel without sending a message."""

    @abstractmethod
    def send_message(self, request: SendRequest) -> SendResult:
        """Submit a single personalized message to an explicitly consenting recipient."""

    @abstractmethod
    def cancel(self) -> None:
        """Signal cooperative cancellation for in-flight campaign loops."""

    @abstractmethod
    def logout(self) -> None:
        """Terminate or clear active authentication/session state safely."""
