"""Immutable, local, versioned Google Forms datasets.

Each successful import creates data/versions/<timestamp>_<random>/ containing
source file, processed features/profiles, held-out labels and manifest.json.
The importer stages all output and publishes it with one directory rename.
No private data is checked into the source distribution.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .pipeline import create
from .storage import DataBundle, load_bundle

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MAX_IMPORT_BYTES = 20 * 1024 * 1024
VERSION_RE = re.compile(r"^v\d{8}T\d{6}Z_[a-f0-9]{10}$")


def data_dir() -> Path:
    """Use an optional external persistent directory for Docker or cloud hosting."""
    return Path(os.environ.get("CONSUMERSIM_DATA_DIR", str(PROJECT_ROOT / "data"))).expanduser().resolve()


def versions_dir(root: str | Path | None = None) -> Path:
    folder = (Path(root).resolve() if root is not None else data_dir()) / "versions"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _version_folder(version_id: str, root: str | Path | None = None) -> Path:
    if not VERSION_RE.fullmatch(version_id):
        raise ValueError("Invalid saved dataset version ID")
    return versions_dir(root) / version_id


def list_versions(root: str | Path | None = None) -> list[dict]:
    """Find only complete, readable versions; ignore incomplete staging folders."""
    results = []
    for folder in versions_dir(root).iterdir():
        if not folder.is_dir() or folder.is_symlink() or not VERSION_RE.fullmatch(folder.name):
            continue
        manifest_path = folder / "manifest.json"
        if not manifest_path.is_file() or not (folder / "processed" / "agent_profiles.jsonl").exists():
            continue
        try:
            meta = json.loads(manifest_path.read_text(encoding="utf-8"))
            if meta.get("version_id") != folder.name:
                continue
            results.append(meta)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    return sorted(results, key=lambda x: x["version_id"], reverse=True)


def import_bytes(raw: bytes, original_filename: str, root: str | Path | None = None, source: str = "upload") -> dict:
    """Save a new immutable version, with fresh output even if input matches an older version.

    Raises on invalid uploads, leaving existing versions untouched.
    source is metadata only; never determines the filename or a destination path.
    """
    filename = Path(original_filename).name
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise ValueError("Upload a Google Forms .csv or .xlsx export")
    if not raw:
        raise ValueError("The uploaded file is empty")
    if len(raw) > MAX_IMPORT_BYTES:
        raise ValueError("File exceeds the 20 MB import limit")
    parent = versions_dir(root)
    version_id = "v" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + secrets.token_hex(5)
    stage = parent / (".staging_" + version_id)
    final = parent / version_id
    if stage.exists() or final.exists():
        raise FileExistsError("Version collision; retry import")
    stage.mkdir(mode=0o700)
    try:
        source_file = stage / ("source" + suffix)
        source_file.write_bytes(raw)
        out = stage / "processed"
        summary = create(source_file, out)
        bundle = load_bundle(out)
        if summary["response_count"] != bundle.count:
            raise ValueError("Imported records do not match processed profiles")
        metadata = {
            "version_id": version_id,
            "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "original_filename": filename,
            "file_type": suffix.lstrip("."),
            "source": source,
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "response_count": bundle.count,
            "manual_review_rows": summary.get("manual_review_rows"),
            "storage_format": 1,
        }
        (stage / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        stage.rename(final)
        return metadata
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def import_file(path: str | Path, root: str | Path | None = None, source: str = "file") -> dict:
    path = Path(path)
    if path.stat().st_size > MAX_IMPORT_BYTES:
        raise ValueError("File exceeds the 20 MB import limit")
    return import_bytes(path.read_bytes(), path.name, root=root, source=source)


def load_version(version_id: str, root: str | Path | None = None) -> DataBundle:
    path = _version_folder(version_id, root)
    meta = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    if meta.get("version_id") != version_id:
        raise ValueError("Dataset metadata does not match the selected version")
    return load_bundle(path / "processed", name=f"{meta['original_filename']} · {version_id}", kind="private")
