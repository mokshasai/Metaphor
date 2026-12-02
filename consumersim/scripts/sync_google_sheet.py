"""Import an authorized Google Sheet as a new local dataset version (never overwrite)."""
from argparse import ArgumentParser
import os
from src.dataset_versions import import_bytes
from src.google_sheets import export_sheet_csv

if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--sheet-id", default=os.environ.get("GOOGLE_SHEET_ID"))
    p.add_argument("--credentials", default=os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON"))
    p.add_argument("--worksheet", default="Form Responses 1")
    args = p.parse_args()
    raw = export_sheet_csv(args.sheet_id, args.credentials, args.worksheet)
    metadata = import_bytes(raw, "google_sheet_export.csv", source="google_sheets")
    print(f"Created {metadata['version_id']} ({metadata['response_count']} profiles)")
