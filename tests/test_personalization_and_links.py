"""Unit tests for dynamic personalization, formatting, Meta variable mapping, and link validation."""

from __future__ import annotations

from datetime import date

from src.core.models import ContactRecord
from src.messaging.links import validate_whatsapp_link
from src.messaging.personalization import (
    detect_unknown_placeholders,
    extract_placeholders,
    format_amount_value,
    format_date_value,
    map_meta_template_parameters,
    personalize_message,
)


def test_format_amount_and_date():
    assert format_amount_value(125000) == "1,25,000"
    assert format_amount_value("1299.5") == "1,299.50"
    assert format_date_value(date(2026, 12, 28)) == "28 Dec 2026"
    assert format_date_value("2026-12-28") == "28 Dec 2026"


def test_personalization_happy_path_and_link():
    contact = ContactRecord(
        name="Aarav",
        whatsapp_number_raw="+919876543210",
        whatsapp_number_e164="+919876543210",
        opt_in_status=True,
        extra_fields={"amount": 12500, "due_date": date(2026, 12, 28), "city": ""},
    )
    body = "Hello {name}, your pending amount is Rs. {amount}. Pay before {due_date} ({city})."
    res = personalize_message(
        template_body=body,
        contact=contact,
        available_headers=["name", "whatsapp_number", "amount", "due_date", "city"],
        default_values={"city": "your city"},
        skip_incomplete=True,
        link_url="https://chat.whatsapp.com/AbCdEfGhIjKlMnOp",
    )
    assert not res.skipped
    assert "Hello Aarav, your pending amount is Rs. 12,500." in res.rendered_text
    assert "28 Dec 2026" in res.rendered_text
    assert "your city" in res.rendered_text
    assert "https://chat.whatsapp.com/AbCdEfGhIjKlMnOp" in res.rendered_text
    assert res.defaults_applied == {"city": "your city"}


def test_unknown_and_missing_placeholders_skip_row():
    contact = ContactRecord(
        name="Priya",
        whatsapp_number_raw="+919876543211",
        whatsapp_number_e164="+919876543211",
        opt_in_status=True,
        extra_fields={"amount": ""},
    )
    body = "Hi {name}, due {amount}, ref {unknown_col}"
    assert extract_placeholders(body) == ["name", "amount", "unknown_col"]
    assert detect_unknown_placeholders(body, ["name", "amount"]) == ["unknown_col"]

    res = personalize_message(
        template_body=body,
        contact=contact,
        available_headers=["name", "amount"],
        skip_incomplete=True,
    )
    assert res.skipped
    assert "unknown_col" in (res.skip_reason or "")
    assert "amount" in (res.skip_reason or "")


def test_map_meta_template_parameters():
    contact = ContactRecord(
        name="Rohan",
        whatsapp_number_raw="+919876543212",
        whatsapp_number_e164="+919876543212",
        opt_in_status=True,
        extra_fields={"amount": 2450, "due_date": "2026-12-30"},
    )
    params, missing = map_meta_template_parameters(
        contact=contact,
        param_mapping=["name", "amount", "due_date"],
    )
    assert missing == []
    assert params == ["Rohan", "2,450", "30 Dec 2026"]


def test_whatsapp_link_validation():
    grp = validate_whatsapp_link("https://chat.whatsapp.com/AbCdEfGhIjKlMnOp")
    assert grp.is_valid_format and grp.link_type == "group"
    assert "does NOT confirm" in grp.active_status_note

    ch = validate_whatsapp_link("https://whatsapp.com/channel/0029VaAbCdEfGhIj")
    assert ch.is_valid_format and ch.link_type == "channel"

    bad_scheme = validate_whatsapp_link("http://chat.whatsapp.com/AbCdEfGhIjKlMnOp")
    assert not bad_scheme.is_valid_format

    bad_host = validate_whatsapp_link("https://example.com/chat")
    assert not bad_host.is_valid_format
