"""Security utilities: secret masking, phone masking, file/input checks, local encryption."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from src.core.exceptions import SecurityError

ALLOWED_EXCEL_EXTENSIONS = {".xlsx"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

# Patterns matching sensitive tokens / Authorization headers in log strings
_BEARER_PATTERN = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_TOKEN_KV_PATTERN = re.compile(
    r"(access_token|app_secret|verify_token|authorization|token)([\"']?\s*[:=]\s*[\"']?)([^\"'\s,}]+)",
    re.IGNORECASE,
)
_META_TOKEN_PATTERN = re.compile(r"\bEAA[A-Za-z0-9]{20,}\b")
_PHONE_PATTERN = re.compile(r"\+\d{8,15}\b")


def mask_secret(value: str | None, visible_prefix: int = 4, visible_suffix: int = 4) -> str:
    """Return a masked representation of a secret string for safe UI display."""
    if not value:
        return ""
    stripped = value.strip()
    if len(stripped) <= visible_prefix + visible_suffix:
        return "•" * len(stripped)
    return f"{stripped[:visible_prefix]}{'•' * 8}{stripped[-visible_suffix:]}"


def mask_phone_number(number: str | None) -> str:
    """Mask a phone number while keeping country code and last 2 digits for diagnostics."""
    if not number:
        return ""
    s = str(number).strip()
    digits = re.sub(r"\D", "", s)
    if len(digits) <= 4:
        return "****"
    prefix = s[:3] if s.startswith("+") else digits[:2]
    return f"{prefix}{'*' * max(4, len(digits) - 4)}{digits[-2:]}"


def redact_sensitive_text(text: str) -> str:
    """Redact Bearer tokens, Meta access tokens, secrets, and full phone numbers from text."""
    if not text:
        return text
    redacted = _BEARER_PATTERN.sub(r"\1[REDACTED]", text)
    redacted = _META_TOKEN_PATTERN.sub("[REDACTED_META_TOKEN]", redacted)
    redacted = _TOKEN_KV_PATTERN.sub(r"\1\2[REDACTED]", redacted)
    redacted = _PHONE_PATTERN.sub(lambda m: mask_phone_number(m.group(0)), redacted)
    return redacted


def validate_excel_upload(filename: str, content_bytes: bytes) -> None:
    """Validate uploaded Excel file extension, size, and basic ZIP/XLSX magic header."""
    if not filename:
        raise SecurityError("Uploaded file must have a filename.")
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXCEL_EXTENSIONS:
        raise SecurityError(
            f"Unsupported file type '{suffix}'. Only .xlsx Excel files are accepted."
        )
    if not content_bytes:
        raise SecurityError("Uploaded file is empty.")
    if len(content_bytes) > MAX_UPLOAD_BYTES:
        raise SecurityError(
            f"Uploaded file exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
        )
    # .xlsx files are OOXML ZIP archives starting with PK\x03\x04
    if not content_bytes.startswith(b"PK\x03\x04"):
        raise SecurityError("Uploaded file does not appear to be a valid .xlsx archive.")


def sanitize_spreadsheet_cell(value: str) -> str:
    """Neutralize CSV/Excel formula injection on exported text cells."""
    if value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        # Preserve legitimate E.164 phone numbers starting with '+' if purely phone chars
        if value[0] == "+" and re.fullmatch(r"\+[\d\s\-()]+", value):
            return value
        return "'" + value
    return value


def _ensure_private_file_mode(path: Path) -> None:
    """Restrict file permissions to owner read/write (0600) where supported."""
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


class LocalCredentialStore:
    """Encrypted local JSON store for Meta credentials using Fernet (AES-128-CBC + HMAC).

    Both the key file and encrypted payload file are created with 0600 permissions and
    excluded from Git via .gitignore.
    """

    def __init__(self, credentials_file: Path, key_file: Path) -> None:
        self.credentials_file = credentials_file
        self.key_file = key_file

    def _get_or_create_key(self) -> bytes:
        self.key_file.parent.mkdir(parents=True, exist_ok=True)
        if self.key_file.exists():
            return self.key_file.read_bytes().strip()
        key = Fernet.generate_key()
        self.key_file.write_bytes(key)
        _ensure_private_file_mode(self.key_file)
        return key

    def save(self, data: dict[str, Any]) -> None:
        self.credentials_file.parent.mkdir(parents=True, exist_ok=True)
        fernet = Fernet(self._get_or_create_key())
        plaintext = json.dumps(data).encode("utf-8")
        token = fernet.encrypt(plaintext)
        self.credentials_file.write_bytes(token)
        _ensure_private_file_mode(self.credentials_file)

    def load(self) -> dict[str, Any]:
        if not self.credentials_file.exists() or not self.key_file.exists():
            return {}
        try:
            fernet = Fernet(self.key_file.read_bytes().strip())
            decrypted = fernet.decrypt(self.credentials_file.read_bytes())
            parsed = json.loads(decrypted.decode("utf-8"))
            return parsed if isinstance(parsed, dict) else {}
        except (InvalidToken, ValueError, OSError):
            return {}

    def clear(self) -> None:
        if self.credentials_file.exists():
            self.credentials_file.unlink()
