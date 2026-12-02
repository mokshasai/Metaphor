"""Run reviewed local teammate model code through the shared ConsumerSim protocol."""
from __future__ import annotations
from argparse import ArgumentParser
from pathlib import Path
from src.storage import load_bundle
from src.scenarios import Scenario
from src.team_adapter import TeamPythonAgent
from src.simulation import run_simulation,save_run


def main():
    p=ArgumentParser(description="Run a trusted local team Python predictor")
    p.add_argument("--module",required=True,help="package.module:function_name")
    p.add_argument("--name",default="Team model")
    p.add_argument("--dataset",required=True)
    p.add_argument("--out",default="data/runs")
    p.add_argument("--limit",type=int,default=None)
    p.add_argument("--percent",type=float,default=25)
    args=p.parse_args()
    bundle=load_bundle(args.dataset,name=Path(args.dataset).name)
    scenario=Scenario(event="price_increase",percent=args.percent,target_brand="Any favorite brand")
    agent=TeamPythonAgent(args.module,name=args.name)
    results=run_simulation(bundle.profiles,scenario,agent,limit=args.limit)
    csv_path,manifest=save_run(args.out,results,scenario,bundle.name,bundle.kind)
    print(f"Wrote {len(results)} predictions: {csv_path} and {manifest}")

if __name__=="__main__":main()
