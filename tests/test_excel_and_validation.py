"""Unit tests for Excel processing (string-preserving phones) and contact validation."""

from __future__ import annotations

import io
from datetime import date

import openpyxl
import pytest

from src.contacts.excel_processor import read_excel_contacts
from src.contacts.validator import validate_contact_rows, validate_phone_number
from src.core.exceptions import ValidationError


def _make_xlsx_bytes(headers: list[str], rows: list[list]) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(headers)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_validate_phone_number_variants():
    ok, e164, cc, err = validate_phone_number("+919876543210", default_region="IN")
    assert ok and e164 == "+919876543210" and "+91" in (cc or "") and err is None

    ok, e164, _, _ = validate_phone_number("9876543210", default_region="IN")
    assert ok and e164 == "+919876543210"

    ok, e164, _, err = validate_phone_number("12345", default_region="IN")
    assert not ok and e164 is None and err is not None


def test_read_excel_preserves_phone_as_string_and_detects_extra_columns():
    data = _make_xlsx_bytes(
        ["name", "whatsapp_number", "amount", "due_date", "city", "opt_in"],
        [
            ["Aarav", 919876543210, 1500, date(2026, 12, 25), "Mumbai", "yes"],
            ["Priya", "+919876543211", 2500.5, date(2026, 12, 28), "", "yes"],
            ["Dup", "+919876543210", 100, date(2026, 12, 29), "Delhi", "yes"],
            ["Bad", "not-a-number", 200, "", "Pune", "yes"],
            ["OptedOut", "+919876543212", 300, "", "Goa", "yes"],
        ],
    )
    headers, extra_cols, rows = read_excel_contacts("test.xlsx", data)
    assert headers == ["name", "whatsapp_number", "amount", "due_date", "city", "opt_in"]
    assert extra_cols == ["amount", "due_date", "city", "opt_in"]
    assert isinstance(rows[0]["whatsapp_number"], str)
    assert rows[0]["whatsapp_number"] == "919876543210"

    report = validate_contact_rows(
        filename="test.xlsx",
        headers=headers,
        extra_columns=extra_cols,
        rows=rows,
        default_region="IN",
        opt_out_numbers={"+919876543212"},
    )
    assert report.total_rows == 5
    assert len(report.valid_contacts) == 2
    assert len(report.duplicate_contacts) == 1
    assert len(report.invalid_contacts) == 1
    assert len(report.opted_out_contacts) == 1
    assert len(report.empty_value_warnings) >= 1


def test_missing_required_columns_raises():
    data = _make_xlsx_bytes(["full_name", "phone"], [["Alice", "+919876543210"]])
    with pytest.raises(ValidationError, match="Missing required column"):
        read_excel_contacts("bad.xlsx", data)
