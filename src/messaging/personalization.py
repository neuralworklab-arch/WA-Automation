"""Dynamic message personalization with placeholder checks, defaults, date & amount formatting."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from src.core.models import ContactRecord, PersonalizationResult

_PLACEHOLDER_RE = re.compile(r"(?<!\{)\{([a-zA-Z_][a-zA-Z0-9_]*)\}(?!\})")


def extract_placeholders(template_body: str) -> list[str]:
    """Return unique placeholders found in template order."""
    seen: set[str] = set()
    ordered: list[str] = []
    for match in _PLACEHOLDER_RE.finditer(template_body):
        key = match.group(1)
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return ordered


def format_amount_value(value: Any) -> str:
    """Format numeric amounts cleanly (Indian grouping for INR-style display, 2 decimals if needed)."""
    if value is None or str(value).strip() == "":
        return ""
    if isinstance(value, bool):
        return str(value)
    raw = str(value).strip().replace(",", "").replace("₹", "").replace("Rs.", "").strip()
    try:
        dec = Decimal(raw)
    except InvalidOperation:
        return str(value).strip()

    quantized = dec.quantize(Decimal("0.01"))
    is_whole = quantized == int(quantized)
    sign = "-" if quantized < 0 else ""
    abs_val = abs(quantized)
    int_part = str(int(abs_val))
    frac_part = f"{abs_val:.2f}".split(".")[1]

    # Indian digit grouping (e.g., 1,23,456)
    if len(int_part) > 3:
        last_three = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted_int = ",".join(groups) + "," + last_three
    else:
        formatted_int = int_part

    return f"{sign}{formatted_int}" if is_whole else f"{sign}{formatted_int}.{frac_part}"


def format_date_value(value: Any, fmt: str = "%d %b %Y") -> str:
    """Format Excel date/datetime objects or ISO date strings cleanly."""
    if value is None or str(value).strip() == "":
        return ""
    if isinstance(value, datetime):
        return value.strftime(fmt)
    if isinstance(value, date):
        return value.strftime(fmt)
    raw = str(value).strip()
    for parse_fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw, parse_fmt).strftime(fmt)
        except ValueError:
            continue
    return raw


def _is_amount_key(key: str) -> bool:
    lk = key.lower()
    return any(token in lk for token in ("amount", "balance", "price", "fee", "due_amt", "total"))


def _is_date_key(key: str) -> bool:
    lk = key.lower()
    return "date" in lk or lk.endswith("_on") or lk.endswith("_at")


def build_contact_context(contact: ContactRecord) -> dict[str, Any]:
    """Flatten core contact fields + dynamic Excel columns into a placeholder context dict."""
    ctx: dict[str, Any] = {
        "name": contact.name,
        "whatsapp_number": contact.whatsapp_number_e164 or contact.whatsapp_number_raw,
    }
    for key, val in contact.extra_fields.items():
        ctx[key] = val
    return ctx


def format_field_value(key: str, value: Any, date_format: str = "%d %b %Y") -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)) or _is_date_key(key):
        return format_date_value(value, fmt=date_format)
    if _is_amount_key(key):
        return format_amount_value(value)
    return str(value).strip()


def detect_unknown_placeholders(template_body: str, available_headers: list[str]) -> list[str]:
    """Identify placeholders that do not match any available Excel column header."""
    available = {h.strip().lower() for h in available_headers} | {"name", "whatsapp_number"}
    placeholders = extract_placeholders(template_body)
    return [p for p in placeholders if p.lower() not in available]


def personalize_message(
    *,
    template_body: str,
    contact: ContactRecord,
    available_headers: list[str],
    default_values: dict[str, str] | None = None,
    skip_incomplete: bool = True,
    link_url: str | None = None,
    date_format: str = "%d %b %Y",
) -> PersonalizationResult:
    """Render a personalized message for one contact with strict validation."""
    defaults = default_values or {}
    placeholders = extract_placeholders(template_body)
    unknown = detect_unknown_placeholders(template_body, available_headers)

    ctx = build_contact_context(contact)
    # Build lowercase lookup so placeholder casing is resilient
    ctx_lower = {k.lower(): (k, v) for k, v in ctx.items()}
    defaults_lower = {k.lower(): v for k, v in defaults.items()}

    missing: list[str] = []
    defaults_applied: dict[str, str] = {}
    resolved: dict[str, str] = {}

    for ph in placeholders:
        lph = ph.lower()
        if lph in ctx_lower:
            orig_key, raw_val = ctx_lower[lph]
            formatted = format_field_value(orig_key, raw_val, date_format=date_format)
            if formatted == "":
                if lph in defaults_lower and str(defaults_lower[lph]).strip() != "":
                    val = str(defaults_lower[lph]).strip()
                    resolved[ph] = val
                    defaults_applied[ph] = val
                else:
                    missing.append(ph)
                    resolved[ph] = f"{{{ph}}}"
            else:
                resolved[ph] = formatted
        else:
            if lph in defaults_lower and str(defaults_lower[lph]).strip() != "":
                val = str(defaults_lower[lph]).strip()
                resolved[ph] = val
                defaults_applied[ph] = val
            else:
                missing.append(ph)
                resolved[ph] = f"{{{ph}}}"

    rendered = template_body
    for ph, val in resolved.items():
        rendered = re.sub(rf"(?<!\{{)\{{{re.escape(ph)}\}}(?!\}})", lambda _m, v=val: v, rendered)

    if link_url and link_url.strip() and link_url.strip() not in rendered:
        rendered = f"{rendered.rstrip()}\n\n{link_url.strip()}"

    skipped = False
    skip_reason = None
    if skip_incomplete and (unknown or missing):
        reasons = []
        if unknown:
            reasons.append(f"unknown placeholder(s): {', '.join(unknown)}")
        if missing:
            reasons.append(f"missing value(s): {', '.join(missing)}")
        skipped = True
        skip_reason = "; ".join(reasons)

    return PersonalizationResult(
        rendered_text=rendered,
        placeholders_found=placeholders,
        unknown_placeholders=unknown,
        missing_values=missing,
        defaults_applied=defaults_applied,
        skipped=skipped,
        skip_reason=skip_reason,
    )


def map_meta_template_parameters(
    *,
    contact: ContactRecord,
    param_mapping: list[str],
    default_values: dict[str, str] | None = None,
    date_format: str = "%d %b %Y",
) -> tuple[list[str], list[str]]:
    """Map ordered Excel columns to Meta template positional parameters {{1}}, {{2}}, ...

    Returns: (resolved_params, missing_column_names)
    """
    defaults = {k.lower(): v for k, v in (default_values or {}).items()}
    ctx = build_contact_context(contact)
    ctx_lower = {k.lower(): (k, v) for k, v in ctx.items()}

    params: list[str] = []
    missing: list[str] = []
    for col in param_mapping:
        lcol = col.strip().lower()
        if lcol in ctx_lower:
            orig_key, raw_val = ctx_lower[lcol]
            formatted = format_field_value(orig_key, raw_val, date_format=date_format)
            if formatted:
                params.append(formatted)
                continue
        if lcol in defaults and str(defaults[lcol]).strip():
            params.append(str(defaults[lcol]).strip())
        else:
            missing.append(col)
            params.append("")
    return params, missing
