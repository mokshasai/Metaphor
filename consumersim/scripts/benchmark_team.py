"""Benchmark one or more teammates' CSV/JSONL exports using a common label set."""
from __future__ import annotations
from argparse import ArgumentParser
from pathlib import Path
import json
import pandas as pd
from src.peer_models import read_predictions
from src.benchmarks import benchmark_many


def main():
    p=ArgumentParser(description="Compare model predictions against a shared survey holdout")
    p.add_argument("--predictions",nargs="+",required=True,help="Model CSV or JSONL files")
    p.add_argument("--labels",required=True,help="Private reviewed label CSV")
    p.add_argument("--out",default="data/runs/team_benchmark")
    p.add_argument("--exploratory",action="store_true",help="Use automatically coded labels; NEVER report as validated accuracy")
    args=p.parse_args()
    labels=pd.read_csv(args.labels,keep_default_na=False,dtype=str)
    models={}
    for filepath in args.predictions:
        name=Path(filepath).stem
        if name in models:
            raise ValueError(f"Duplicate model filename stem {name}; rename files")
        models[name]=read_predictions(filepath,model_name=name)
    table,details=benchmark_many(models,labels,verified_only=not args.exploratory)
    out=Path(args.out)
    out.mkdir(parents=True,exist_ok=True)
    table.to_csv(out/"scoreboard.csv",index=False)
    for name,item in details.items():
        slug="".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
        item["matched"].to_csv(out/f"{slug}_errors_PRIVATE.csv",index=False)
        (out/f"{slug}_classes.json").write_text(json.dumps(item["per_class"],indent=2),encoding="utf-8")
    print(table.to_string(index=False))
    if args.exploratory:
        print("\nWARNING: EXPLORATORY automatic labels only; NOT validated accuracy.")
    elif not any(item["eligible"] for item in details.values()):
        print("\nNo verified labels available. Review human answers first.")
    print(f"Saved to {out}")

if __name__=="__main__":main()
