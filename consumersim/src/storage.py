"""Dataset storage/loading helpers. Only explicit local paths are ever read."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import json
import pandas as pd

@dataclass
class DataBundle:
    """One fully prepared dataset. Human labels remain separate from model-facing profiles."""
    name: str
    kind: str
    profiles: list[dict]
    features: pd.DataFrame
    labels: pd.DataFrame
    review: pd.DataFrame
    qa: dict

    @property
    def count(self) -> int:
        return len(self.profiles)


def load_bundle(folder: str | Path, name: str = "Survey responses", kind: str = "private") -> DataBundle:
    root = Path(folder)
    profiles_path = root / "agent_profiles.jsonl"
    if not profiles_path.exists():
        raise FileNotFoundError(f"Missing required file: {profiles_path}")
    with profiles_path.open(encoding="utf-8") as fp:
        profiles = [json.loads(line) for line in fp if line.strip()]
    if not profiles:
        raise ValueError("Agent profiles file contains no records")
    ids = [p.get("agent_id") for p in profiles]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate agent IDs: cannot reliably evaluate this dataset")
    def read_csv(n: str):
        path = root / n
        return pd.read_csv(path, keep_default_na=False) if path.exists() else pd.DataFrame()
    qa_file = root / "qa_summary.json"
    qa = json.loads(qa_file.read_text(encoding="utf-8")) if qa_file.exists() else {}
    return DataBundle(
        name=name,kind=kind,profiles=profiles,
        features=read_csv("cleaned_features.csv"),
        labels=read_csv("evaluation_labels_PRIVATE.csv"),
        review=read_csv("manual_review_PRIVATE.csv"),qa=qa,
    )


def save_csv_bytes(data: pd.DataFrame) -> bytes:
    return data.to_csv(index=False).encode("utf-8-sig")
