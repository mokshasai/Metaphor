"""Optional read-only Google Sheets connector.

The CLI stores the returned raw CSV as a NEW immutable local dataset version.
Credentials and sheet content are never packaged with ConsumerSim.
"""
from __future__ import annotations
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory

from .pipeline import create
from .storage import load_bundle

READONLY_SCOPE = ["https://www.googleapis.com/auth/spreadsheets.readonly"]


def export_sheet_csv(spreadsheet_id: str, credentials_path: str, worksheet_name: str = "Form Responses 1") -> bytes:
    if not spreadsheet_id or not credentials_path:
        raise ValueError("Spreadsheet ID and credential file path are required")
    try:
        import gspread
        from google.oauth2.service_account import Credentials
    except ImportError as exc:
        raise ImportError("Install optional Sheets packages: pip install -r requirements-google.txt") from exc
    credentials = Credentials.from_service_account_file(credentials_path, scopes=READONLY_SCOPE)
    client = gspread.authorize(credentials)
    rows = client.open_by_key(spreadsheet_id).worksheet(worksheet_name).get_all_values()
    if len(rows) < 2:
        raise ValueError("The selected sheet has no responses")
    width = len(rows[0])
    if any(len(row) > width for row in rows[1:]):
        raise ValueError("The sheet contains a row with too many columns")
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    for row in rows:
        writer.writerow(row + [""] * (width - len(row)))
    return out.getvalue().encode("utf-8-sig")


def sync_sheet(spreadsheet_id: str, credentials_path: str, worksheet_name: str = "Form Responses 1"):
    """Backwards-compatible ephemeral in-memory preview, with no data persistence."""
    raw = export_sheet_csv(spreadsheet_id, credentials_path, worksheet_name)
    with TemporaryDirectory(prefix="consumersim_sheet_") as temp:
        source = Path(temp) / "sheet.csv"
        source.write_bytes(raw)
        out = Path(temp) / "processed"
        create(source, out)
        return load_bundle(out, name=f"Synced Google Sheet: {worksheet_name}", kind="private")
