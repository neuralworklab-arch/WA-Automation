"""Export campaign message history to downloadable Excel (.xlsx) and CSV bytes."""

from __future__ import annotations

import io
from typing import Sequence

import pandas as pd

from src.core.security import sanitize_spreadsheet_cell
from src.db.models import MessageRecordORM


def _messages_to_dataframe(records: Sequence[MessageRecordORM]) -> pd.DataFrame:
    rows = []
    for r in records:
        rows.append(
            {
                "Campaign ID": r.campaign_uid,
                "Recipient Name": sanitize_spreadsheet_cell(r.recipient_name),
                "Recipient Number": r.recipient_number_e164,
                "Personalized Message": sanitize_spreadsheet_cell(r.personalized_message),
                "Sending Mode": r.sending_mode,
                "Category": r.message_category or "",
                "Status": r.status,
                "Status Evidence": r.status_evidence or "",
                "Failure Reason": sanitize_spreadsheet_cell(r.failure_reason or ""),
                "Provider Message ID": r.provider_message_id or "",
                "Est. Unit Cost (INR)": r.estimated_unit_cost_inr,
                "Timestamp (UTC)": r.created_at.strftime("%Y-%m-%d %H:%M:%S")
                if r.created_at
                else "",
            }
        )
    return pd.DataFrame(rows)


def export_messages_to_csv_bytes(records: Sequence[MessageRecordORM]) -> bytes:
    df = _messages_to_dataframe(records)
    return df.to_csv(index=False).encode("utf-8")


def export_messages_to_excel_bytes(records: Sequence[MessageRecordORM]) -> bytes:
    df = _messages_to_dataframe(records)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Campaign History")
    return buf.getvalue()
