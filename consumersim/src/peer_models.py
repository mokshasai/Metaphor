"""Normalize teammates' exported predictions without importing their training data.

Input contract: one prediction per agent_id, using model_name, choice and optional
reason.  Only prediction IDs are joined to separately stored response labels.
The importer rejects duplicates and non-supported classes to avoid fake accuracy.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import pandas as pd

# Explicit synonyms only: 'yes'/'no' are too ambiguous to map to behaviors.
ALIASES = {
    "keep": "keep", "stay": "keep", "continue": "keep", "loyal": "keep",
    "keep buying": "keep", "continue buying": "keep", "same brand": "keep",
    "switch": "switch", "switch brand": "switch", "switch brands": "switch",
    "change brand": "switch", "change brands": "switch", "alternative": "switch",
    "buy_less": "buy_less", "buy less": "buy_less", "reduce": "buy_less",
    "reduce consumption": "buy_less", "decrease consumption": "buy_less",
    "stop": "stop", "quit": "stop", "stop buying": "stop", "skip": "stop",
    "no purchase": "stop", "not buy": "stop",
    "uncertain": "uncertain", "unknown": "uncertain", "unsure": "uncertain",
    "abstain": "uncertain", "ambiguous": "uncertain", "cannot predict": "uncertain",
    "not_exposed": "not_exposed", "not exposed": "not_exposed",
    "buy_more": "buy_more", "buy more": "buy_more", "increase": "buy_more",
}
COLUMN_ALIASES = {
    "agent_id": ("agent_id", "consumer_id", "respondent_id", "profile_id", "id"),
    "choice": ("choice", "prediction", "predicted_label", "predicted_choice", "pred_label", "decision"),
    "reason": ("reason", "rationale", "explanation"),
    "model_name": ("model_name", "model", "method"),
}


def normalize_choice(value: object) -> str:
    """Fail closed on class labels; don't silently convert 'yes' into 'keep'."""
    token = re.sub(r"\s+", " ", str(value or "").strip().lower().replace("-", "_")).strip()
    if token not in ALIASES:
        raise ValueError(f"Unknown choice label {value!r}; edit the mapping if its meaning is verified")
    return ALIASES[token]


def _rename_headers(frame: pd.DataFrame) -> pd.DataFrame:
    rename = {}
    found = {}
    for col in frame.columns:
        key = str(col).strip().lower().replace(" ", "_")
        matches = [canonical for canonical, variants in COLUMN_ALIASES.items() if key in variants]
        if matches:
            canonical = matches[0]
            if canonical in found:
                raise ValueError(f"Multiple columns map to {canonical!r}: {found[canonical]!r}, {col!r}")
            found[canonical] = col
            rename[col] = canonical
    return frame.rename(columns=rename)


def normalize_predictions(frame: pd.DataFrame, model_name: str = "teammate_model") -> pd.DataFrame:
    """Validate a model's outputs, preserve original ordering, and restrict fields.

    Refuses duplicates, empty IDs, and unsupported labels. Ground-truth columns,
    if present in a teammate export, are deliberately discarded from model data.
    """
    if frame.empty:
        raise ValueError("Prediction file contains no rows")
    data = _rename_headers(frame.copy())
    missing = {"agent_id", "choice"} - set(data.columns)
    if missing:
        raise ValueError(f"Predictions missing required columns: {sorted(missing)}")
    data["agent_id"] = data["agent_id"].map(lambda v: str(v).strip() if pd.notna(v) else "")
    if data["agent_id"].eq("").any():
        raise ValueError("Predictions contain empty agent_id values")
    if data["agent_id"].duplicated().any():
        examples = data.loc[data["agent_id"].duplicated(), "agent_id"].head(5).tolist()
        raise ValueError(f"Duplicate predictions for agent_id: {examples}")
    data["choice"] = data["choice"].map(normalize_choice)
    if "model_name" not in data.columns:
        data["model_name"] = model_name
    else:
        names = data["model_name"].astype(str).str.strip()
        if (names == "").any() or names.nunique() > 1:
            raise ValueError("Each imported file must contain exactly one non-empty model_name")
        data["model_name"] = names
    if "reason" not in data.columns:
        data["reason"] = ""
    data["reason"] = data["reason"].fillna("").astype(str).str.slice(0, 500)
    return data[["agent_id", "choice", "reason", "model_name"]].copy()


def read_predictions(source: str | Path | bytes | BytesIO, filename: str | None = None,
                     model_name: str = "teammate_model") -> pd.DataFrame:
    """Load teammate CSV or JSONL predictions (no pickles or code execution)."""
    if isinstance(source, (str, Path)):
        path = Path(source)
        suffix = path.suffix.lower()
        if suffix == ".csv":
            frame = pd.read_csv(path, keep_default_na=False, dtype=str)
        elif suffix == ".jsonl":
            frame = pd.read_json(path, lines=True, dtype={"agent_id": str})
        else:
            raise ValueError("Prediction file must be .csv or .jsonl")
    else:
        if filename is None:
            raise ValueError("filename required when reading uploaded bytes")
        suffix = Path(filename).suffix.lower()
        raw = source.getvalue() if hasattr(source, "getvalue") else bytes(source)
        if len(raw) > 5_000_000:
            raise ValueError("Upload exceeds 5 MB limit")
        if suffix == ".csv":
            frame = pd.read_csv(BytesIO(raw), keep_default_na=False, dtype=str)
        elif suffix == ".jsonl":
            frame = pd.read_json(BytesIO(raw), lines=True, dtype={"agent_id": str})
        else:
            raise ValueError("Prediction file must be .csv or .jsonl")
    return normalize_predictions(frame, model_name=model_name)
