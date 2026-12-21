"""Generate sample_data/sample_contacts.xlsx with dummy numbers & 5 extra dynamic columns."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import openpyxl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_FILE = PROJECT_ROOT / "sample_data" / "sample_contacts.xlsx"


def generate() -> Path:
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Contacts"

    headers = [
        "name",
        "whatsapp_number",
        "amount",
        "due_date",
        "city",
        "customer_id",
        "product_name",
        "opt_in",
    ]
    ws.append(headers)

    # Clearly dummy test numbers (never real customer contacts)
    rows = [
        ["Aarav Test", "+919000000001", 2450, date(2026, 12, 28), "Mumbai", "CUST-101", "Pro Plan", "yes"],
        ["Priya Dummy", "+919000000002", 1299.5, date(2026, 12, 30), "Bengaluru", "CUST-102", "Starter Plan", "yes"],
        ["Rohan Sample", "919000000003", 125000, date(2027, 1, 5), "Delhi", "CUST-103", "Annual Suite", "yes"],
        ["Ananya Duplicate", "+919000000001", 500, date(2026, 12, 29), "Pune", "CUST-104", "Addon Pack", "yes"],
        ["Invalid Phone", "12345", 900, date(2026, 12, 31), "Chennai", "CUST-105", "Pro Plan", "yes"],
        ["Missing Amount", "+919000000004", "", date(2027, 1, 10), "Hyderabad", "CUST-106", "Basic Plan", "yes"],
        ["No Opt-In", "+919000000005", 750, date(2027, 1, 12), "Kolkata", "CUST-107", "Basic Plan", "no"],
        ["Global Sample", "+14155550199", 49, date(2027, 1, 15), "San Francisco", "CUST-108", "Cloud Tier", "yes"],
    ]

    for row in rows:
        ws.append(row)

    # Store phone number column explicitly as text format '@'
    for cell in ws["B"][1:]:
        cell.number_format = "@"

    # Adjust column widths for clean readability
    widths = [20, 20, 12, 14, 16, 14, 18, 10]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = width

    wb.save(OUTPUT_FILE)
    return OUTPUT_FILE


if __name__ == "__main__":
    path = generate()
    print(f"Generated sample Excel file: {path}")
