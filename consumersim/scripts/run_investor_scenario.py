"""Run the new investor stress path from CLI without Streamlit or API keys.

Example:
  python -m scripts.run_investor_scenario --dataset data/versions/<version_id>/processed --target Monster --output data/runs/investor
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from src.storage import load_bundle
from src.investor_workflow import (
    MarketShock, run_stress_test, monthly_signals, company_sensitivity, analyst_questions,
)


def main(argv: list[str] | None = None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset",required=True,help="Folder containing model-facing profiles")
    ap.add_argument("--target",default="Monster")
    ap.add_argument("--target-price",type=float,default=18)
    ap.add_argument("--rival-price",type=float,default=12)
    ap.add_argument("--squeeze",type=float,default=15)
    ap.add_argument("--cost",type=float,default=10)
    ap.add_argument("--months",type=int,default=6)
    ap.add_argument("--output",default="data/runs/investor")
    args=ap.parse_args(argv)
    bundle=load_bundle(args.dataset,name=Path(args.dataset).name)
    scenario=MarketShock(target_brand=args.target,target_price_pct=args.target_price,
                         rival_price_pct=args.rival_price,discretionary_squeeze_pct=args.squeeze,
                         commodity_cost_pct=args.cost,months=args.months)
    decisions=run_stress_test(bundle.profiles,scenario)
    monthly=monthly_signals(decisions)
    finance=company_sensitivity(monthly,scenario)
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    decisions.to_csv(out/"decisions.csv",index=False)
    monthly.to_csv(out/"behavioral_signals.csv",index=False)
    finance.to_csv(out/"financial_sensitivity.csv",index=False)
    (out/"assumptions.json").write_text(json.dumps({"data_source":args.dataset,"shock":scenario.as_dict(),
        "warning":"Heuristic scenario, not a validated market forecast"},indent=2),encoding="utf-8")
    q=analyst_questions(scenario,monthly.iloc[-1].to_dict(),finance.iloc[-1].to_dict())
    (out/"earnings_questions.md").write_text("\n\n".join(f"## {x['theme']}\n\n{x['question']}\n\n{x['prepare']}" for x in q),encoding="utf-8")
    print(f"Wrote 5 scenario files to {out} (source profiles={bundle.count}, months={scenario.months})")
    print(monthly[["month","eligible_profiles","coverage_pct","volume_delta_pct"]].to_string(index=False))
    return out


if __name__=="__main__":
    main()
