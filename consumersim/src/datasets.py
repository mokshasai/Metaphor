"""Isolated SocSci210 dataset sampling for *research only*.

Never merge SocSci210 participants into the energy-drink survey table. Download only
when explicitly requested; this function streams a bounded preview.
"""
from __future__ import annotations
from itertools import islice
import json
from pathlib import Path

HF_DATASET = "socratesft/SocSci210"
HF_MODEL = "socratesft/socrates-llama3-8b-sft"


def sample_socsci(limit: int = 25) -> list[dict]:
    if not 1 <= limit <= 200:raise ValueError("Sample limit must be between 1 and 200")
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise ImportError("To sample SocSci210 run: pip install -r requirements-research.txt") from exc
    stream = load_dataset(HF_DATASET,split="train",streaming=True)
    # Sample fields are representative only, not an evaluation split.
    keys = ("sample_id","participant","study_id","task_num","condition_num","demographic","stimuli","response")
    return [{k:r.get(k) for k in keys} for r in islice(stream,limit)]


def write_socsci_sample(out_path: str | Path, limit: int = 25) -> int:
    data=sample_socsci(limit)
    out=Path(out_path);out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("w",encoding="utf-8") as fp:
        for r in data:fp.write(json.dumps(r,ensure_ascii=False,default=str)+"\n")
    return len(data)
