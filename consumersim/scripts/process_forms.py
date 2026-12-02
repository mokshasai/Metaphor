"""Versioned CLI import for a Google Forms CSV/XLSX export."""
from argparse import ArgumentParser
from pathlib import Path
from src.dataset_versions import import_file, data_dir

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Original .xlsx or .csv export")
    args = parser.parse_args()
    entry = import_file(args.input)
    print(f"Created {entry['version_id']} ({entry['response_count']} responses) in {data_dir() / 'versions'}")
