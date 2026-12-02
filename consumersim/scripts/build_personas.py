"""Export evidence-grounded consumer personas from an existing processed dataset.

Usage: python -m scripts.build_personas --dataset data/versions/<version_id>/processed
"""
from __future__ import annotations
import argparse
from pathlib import Path
from src.storage import load_bundle
from src.personas import write_personas, export_segment_summary, personas_from_profiles
import csv


def run(dataset: str | Path) -> tuple[int,int]:
    dataset = Path(dataset)
    bundle = load_bundle(dataset)
    personas = personas_from_profiles(bundle.profiles)
    n = write_personas(bundle.profiles, dataset / "personas.jsonl")
    summary = export_segment_summary(personas)
    with (dataset / "persona_segments.csv").open("w", newline="", encoding="utf-8") as fp:
        writer = csv.DictWriter(fp, fieldnames=["segment", "count"])
        writer.writeheader(); writer.writerows(summary)
    return n, len(summary)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--dataset",required=True,help="Directory containing agent_profiles.jsonl")
    args=parser.parse_args()
    n,segments=run(args.dataset)
    print(f"Generated {n} personas and {segments} segments in {args.dataset}")
