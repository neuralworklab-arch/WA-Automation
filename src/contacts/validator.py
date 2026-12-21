"""International phone number validation, duplicate detection, and opt-out filtering."""

from __future__ import annotations

import re
from typing import Any

import phonenumbers
from phonenumbers import NumberParseException

from src.core.models import ContactRecord, ExcelValidationReport

_OPT_IN_TRUE_VALUES = {"yes", "true", "1", "y", "opted_in", "opted-in", "confirmed", "consent"}


def parse_opt_in_value(value: Any, default: bool = False) -> bool:
    """Parse an optional opt_in / consent column value conservatively."""
    if value is None or str(value).strip() == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in _OPT_IN_TRUE_VALUES


def validate_phone_number(
    raw_number: str, default_region: str = "IN"
) -> tuple[bool, str | None, str | None, str | None]:
    """Validate and normalize a phone number to E.164 format.

    Returns: (is_valid, e164_or_none, country_code_or_none, error_reason_or_none)
    """
    raw = str(raw_number or "").strip()
    if not raw:
        return False, None, None, "Empty phone number."

    # Keep leading '+' and digits only for parsing safety
    cleaned = re.sub(r"[^\d+]", "", raw)
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]

    try:
        parsed = phonenumbers.parse(cleaned, None if cleaned.startswith("+") else default_region)
    except NumberParseException as exc:
        return False, None, None, f"Invalid phone format: {exc}"

    if not phonenumbers.is_possible_number(parsed):
        return False, None, None, "Phone number length is not possible for its country code."
    if not phonenumbers.is_valid_number(parsed):
        return False, None, None, "Phone number is not valid for its country/region."

    region = phonenumbers.region_code_for_number(parsed)
    e164 = phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    return True, e164, f"+{parsed.country_code} ({region or 'UNK'})", None


def validate_contact_rows(
    *,
    filename: str,
    headers: list[str],
    extra_columns: list[str],
    rows: list[dict[str, Any]],
    default_region: str = "IN",
    opt_out_numbers: set[str] | None = None,
    assume_opt_in_if_column_missing: bool = False,
) -> ExcelValidationReport:
    """Validate all rows from an Excel sheet or manual contact batch."""
    opt_outs = opt_out_numbers or set()
    seen_e164: set[str] = set()

    valid_contacts: list[ContactRecord] = []
    invalid_contacts: list[ContactRecord] = []
    duplicate_contacts: list[ContactRecord] = []
    opted_out_contacts: list[ContactRecord] = []
    empty_value_warnings: list[dict[str, Any]] = []

    has_opt_in_col = "opt_in" in headers or "consent" in headers

    for idx, row in enumerate(rows, start=2):  # Row 1 is header
        name = str(row.get("name", "") or "").strip()
        raw_num = str(row.get("whatsapp_number", "") or "").strip()

        issues: list[str] = []
        if not name:
            issues.append("Missing required 'name'.")

        is_num_valid, e164, country_code, num_err = validate_phone_number(
            raw_num, default_region=default_region
        )
        if not is_num_valid and num_err:
            issues.append(num_err)

        extra_fields = {k: row.get(k, "") for k in extra_columns}
        for col, val in extra_fields.items():
            if val is None or str(val).strip() == "":
                empty_value_warnings.append(
                    {"row": idx, "name": name or "(blank)", "column": col}
                )

        if has_opt_in_col:
            opt_raw = row.get("opt_in", row.get("consent"))
            opt_in_status = parse_opt_in_value(opt_raw, default=False)
            opt_in_source = f"excel:{filename}" if opt_in_status else None
        else:
            opt_in_status = assume_opt_in_if_column_missing
            opt_in_source = "manual_confirmation" if assume_opt_in_if_column_missing else None

        is_duplicate = False
        is_opted_out = False
        if e164:
            if e164 in seen_e164:
                is_duplicate = True
                issues.append("Duplicate WhatsApp number in upload.")
            else:
                seen_e164.add(e164)
            if e164 in opt_outs:
                is_opted_out = True
                issues.append("Recipient is on the opt-out list.")

        record = ContactRecord(
            name=name or "(missing)",
            whatsapp_number_raw=raw_num,
            whatsapp_number_e164=e164,
            country_code=country_code,
            opt_in_status=opt_in_status,
            opt_in_source=opt_in_source,
            extra_fields=extra_fields,
            is_valid=(bool(name) and is_num_valid),
            is_duplicate=is_duplicate,
            is_opted_out=is_opted_out,
            issues=issues,
        )

        if not record.is_valid:
            invalid_contacts.append(record)
        elif record.is_duplicate:
            duplicate_contacts.append(record)
        elif record.is_opted_out:
            opted_out_contacts.append(record)
        else:
            valid_contacts.append(record)

    return ExcelValidationReport(
        filename=filename,
        headers=headers,
        extra_columns=extra_columns,
        total_rows=len(rows),
        valid_contacts=valid_contacts,
        invalid_contacts=invalid_contacts,
        duplicate_contacts=duplicate_contacts,
        opted_out_contacts=opted_out_contacts,
        empty_value_warnings=empty_value_warnings,
    )
