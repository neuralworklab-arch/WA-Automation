"""Excel upload processing with strict string preservation for phone numbers."""

from __future__ import annotations

import io
from typing import Any

import openpyxl
import pandas as pd

from src.core.exceptions import ValidationError
from src.core.security import validate_excel_upload

REQUIRED_COLUMNS = ("name", "whatsapp_number")


def _clean_cell_value(value: Any) -> str:
    """Convert an Excel cell value to a clean string without float trailing .0 artifacts."""
    if value is None:
        return ""
    if isinstance(value, float):
        if pd.isna(value):
            return ""
        if value.is_integer():
            return str(int(value))
        return str(value)
    if isinstance(value, int):
        return str(value)
    return str(value).strip()


def read_excel_contacts(
    filename: str, content_bytes: bytes
) -> tuple[list[str], list[str], list[dict[str, Any]]]:
    """Read an .xlsx file into (headers, extra_columns, row_dicts).

    Phone numbers are read strictly as strings via openpyxl so leading zeros,
    plus signs, and long integers are never corrupted by Excel/pandas float inference.
    """
    validate_excel_upload(filename, content_bytes)

    try:
        workbook = openpyxl.load_workbook(
            filename=io.BytesIO(content_bytes), read_only=True, data_only=True
        )
    except Exception as exc:
        raise ValidationError(f"Unable to parse Excel file '{filename}': {exc}") from exc

    try:
        sheet = workbook.active
        if sheet is None:
            raise ValidationError("Excel workbook contains no active worksheet.")

        rows_iter = sheet.iter_rows(values_only=True)
        try:
            raw_headers = next(rows_iter)
        except StopIteration as exc:
            raise ValidationError("Excel worksheet is empty.") from exc

        headers: list[str] = []
        seen: set[str] = set()
        for idx, h in enumerate(raw_headers):
            normalized = _clean_cell_value(h).strip().lower().replace(" ", "_")
            if not normalized:
                normalized = f"column_{idx + 1}"
            # Avoid silently colliding duplicate column names
            unique_name = normalized
            counter = 2
            while unique_name in seen:
                unique_name = f"{normalized}_{counter}"
                counter += 1
            seen.add(unique_name)
            headers.append(unique_name)

        missing = [col for col in REQUIRED_COLUMNS if col not in headers]
        if missing:
            raise ValidationError(
                f"Missing required column(s): {', '.join(missing)}. "
                f"Found columns: {', '.join(headers)}"
            )

        extra_columns = [h for h in headers if h not in REQUIRED_COLUMNS]

        rows: list[dict[str, Any]] = []
        for raw_row in rows_iter:
            # Skip completely empty rows
            if all(v is None or str(v).strip() == "" for v in raw_row):
                continue
            row_dict: dict[str, Any] = {}
            for idx, col in enumerate(headers):
                val = raw_row[idx] if idx < len(raw_row) else None
                if col == "whatsapp_number":
                    # Preserve phone number strictly as string
                    row_dict[col] = _clean_cell_value(val)
                elif val is None or (isinstance(val, float) and pd.isna(val)):
                    row_dict[col] = ""
                else:
                    row_dict[col] = val
            rows.append(row_dict)

        return headers, extra_columns, rows
    finally:
        workbook.close()
