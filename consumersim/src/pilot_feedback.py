"""Explicit pilot testers' feedback, persisted locally outside the distributed code."""
from __future__ import annotations
import json
from pathlib import Path
from uuid import uuid4
from datetime import datetime, timezone
from .dataset_versions import data_dir


def save_feedback(role: str, clarity: int, usefulness: int, comment: str, *, dataset_id: str) -> Path:
    if not (1 <= clarity <= 5 and 1 <= usefulness <= 5):
        raise ValueError("Ratings must be between 1 and 5")
    folder = data_dir() / "feedback"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ_") + uuid4().hex[:10] + ".json")
    payload={"timestamp_utc":datetime.now(timezone.utc).isoformat(),"role":str(role)[:80],
             "clarity_1_to_5":int(clarity),"usefulness_1_to_5":int(usefulness),
             "comment":str(comment)[:500],"dataset_id":str(dataset_id)[:100]}
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target
