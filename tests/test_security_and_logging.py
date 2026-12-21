"""Unit tests for security masking, log redaction, upload validation, and Fernet local storage."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from src.core.exceptions import SecurityError
from src.core.logging_setup import SensitiveDataFilter
from src.core.security import (
    LocalCredentialStore,
    mask_phone_number,
    mask_secret,
    redact_sensitive_text,
    sanitize_spreadsheet_cell,
    validate_excel_upload,
)


def test_mask_secret():
    assert mask_secret("EAAGm0PX4ZCpsBA1234567890xyz") == "EAAG••••••••0xyz"
    assert mask_secret("short") == "•••••"
    assert mask_secret("") == ""


def test_mask_phone_number():
    masked = mask_phone_number("+919876543210")
    assert masked.endswith("10")
    assert "98765432" not in masked
    assert "*" in masked


def test_redact_sensitive_text():
    raw = "Authorization: Bearer EAAGm0PX4ZCpsBA1234567890ABCDEF sent to +919876543210 access_token=secret123"
    redacted = redact_sensitive_text(raw)
    assert "EAAGm0PX4ZCpsBA1234567890ABCDEF" not in redacted
    assert "secret123" not in redacted
    assert "+919876543210" not in redacted
    assert "[REDACTED]" in redacted


def test_logging_filter_redacts_record():
    flt = SensitiveDataFilter()
    rec = logging.LogRecord(
        name="wa_automation.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Token=%s phone=%s",
        args=("EAAG1234567890123456789012345", "+919876543210"),
        exc_info=None,
    )
    assert flt.filter(rec) is True
    assert "EAAG1234567890123456789012345" not in rec.msg
    assert "+919876543210" not in rec.msg


def test_validate_excel_upload_rejects_bad_files():
    with pytest.raises(SecurityError):
        validate_excel_upload("contacts.csv", b"a,b\n1,2")
    with pytest.raises(SecurityError):
        validate_excel_upload("contacts.xlsx", b"")
    with pytest.raises(SecurityError):
        validate_excel_upload("fake.xlsx", b"not-a-zip-archive")


def test_sanitize_spreadsheet_cell():
    assert sanitize_spreadsheet_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_spreadsheet_cell("+919876543210") == "+919876543210"
    assert sanitize_spreadsheet_cell("Normal Name") == "Normal Name"


def test_local_credential_store_roundtrip(tmp_path: Path):
    cred_file = tmp_path / "creds.enc"
    key_file = tmp_path / ".secret.key"
    store = LocalCredentialStore(cred_file, key_file)
    payload = {"access_token": "super-secret-token", "phone_number_id": "12345"}
    store.save(payload)

    # Ensure stored bytes are encrypted, not plaintext
    raw_bytes = cred_file.read_bytes()
    assert b"super-secret-token" not in raw_bytes

    assert store.load() == payload
    store.clear()
    assert store.load() == {}
