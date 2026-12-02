"""Command-line reproducible offline scenario runner for experiments/CI."""
from argparse import ArgumentParser
from pathlib import Path
import json
from src.storage import load_bundle
from src.agents import RulesAgent
from src.scenarios import Scenario,SCENARIO_TYPES
from src.simulation import run_simulation,summarize_decisions,save_run

if __name__=='__main__':
    parser=ArgumentParser(description="Run a deterministic consumer scenario without the dashboard")
    parser.add_argument('--dataset',required=True)
    parser.add_argument('--event',choices=list(SCENARIO_TYPES),default='price_increase')
    parser.add_argument('--percent',type=float,default=25)
    parser.add_argument('--brand',default='Any favorite brand')
    parser.add_argument('--reference-price',type=float,default=3)
    parser.add_argument('--output',default='data/runs')
    args=parser.parse_args()
    bundle=load_bundle(args.dataset,name=Path(args.dataset).name,kind='local')
    scenario=Scenario(event=args.event,percent=args.percent,target_brand=args.brand,reference_price=args.reference_price)
    results=run_simulation(bundle.profiles,scenario,RulesAgent())
    f,m=save_run(args.output,results,scenario,bundle.name,bundle.kind)
    print(json.dumps({'csv':str(f),'metadata':str(m),'summary':summarize_decisions(results)},indent=2))
