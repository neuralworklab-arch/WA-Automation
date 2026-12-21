"""Custom exception hierarchy for the WhatsApp automation system."""


class WAAutomationError(Exception):
    """Base exception for application errors."""


class ConfigurationError(WAAutomationError):
    """Raised when required configuration or credentials are missing/invalid."""


class ValidationError(WAAutomationError):
    """Raised when uploaded files, contacts, or message templates fail validation."""


class SecurityError(WAAutomationError):
    """Raised on security violations (e.g., unsafe upload, bad webhook signature)."""


class SenderError(WAAutomationError):
    """Raised when a sender encounters an error."""

    def __init__(
        self,
        message: str,
        *,
        uncertain_outcome: bool = False,
        error_code: str | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.uncertain_outcome = uncertain_outcome
        self.error_code = error_code
        self.retryable = retryable


class MetaAPIError(SenderError):
    """Raised on errors returned by the Meta WhatsApp Cloud API."""


class RateLimitError(MetaAPIError):
    """Raised when Meta API throughput or messaging limits are exceeded."""


class PlaywrightSessionError(SenderError):
    """Raised when the Playwright WhatsApp Web session expires or fails."""


class DuplicateSendError(WAAutomationError):
    """Raised when attempting to send a message already recorded for a campaign."""
