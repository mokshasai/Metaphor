"""Batch simulation and run persistence, completely independent of Streamlit."""
from __future__ import annotations
from datetime import datetime,timezone
import json
from pathlib import Path
import pandas as pd
from .agents import ConsumerModel
from .scenarios import Scenario,event_id


def run_simulation(profiles: list[dict], scenario: Scenario, model: ConsumerModel, limit: int | None = None, progress=None) -> pd.DataFrame:
    if not profiles:raise ValueError("No consumer profiles to simulate")
    if limit is not None and limit <= 0:raise ValueError("limit must be positive")
    items = profiles[:limit] if limit is not None else profiles
    out=[]
    for index,profile in enumerate(items,1):
        try:
            result = model.predict(profile, scenario).as_dict()
        except Exception as exc:
            # One inaccessible endpoint or invalid output does not corrupt the entire simulation.
            result = {"agent_id":profile.get("agent_id","unknown"),"choice":"uncertain",
                      "reason":f"Model call failed ({type(exc).__name__}).", "affected":True,
                      "used_fallback_price":False,"method":getattr(model,"name",type(model).__name__),
                      "base_price":None,"scenario_price":None}
        out.append(result)
        if progress:progress(index,len(items))
    return pd.DataFrame(out)


def summarize_decisions(df: pd.DataFrame) -> dict:
    counts=df["choice"].value_counts().to_dict() if not df.empty else {}
    exposed=int(df["affected"].sum()) if not df.empty else 0
    return {"total":len(df),"exposed":exposed,"not_exposed":len(df)-exposed,
            "counts":counts,"switch_rate_exposed":round(100*counts.get("switch",0)/exposed,1) if exposed else 0.0,
            "fallback_price_count":int(df["used_fallback_price"].sum()) if not df.empty else 0,
            "uncertain_rate_exposed":round(100*counts.get("uncertain",0)/exposed,1) if exposed else 0.0}


def save_run(folder: str | Path, decisions: pd.DataFrame, scenario: Scenario, dataset_name: str, source_kind: str) -> tuple[Path,Path]:
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    run_id=event_id()
    csv_path=folder/f"{run_id}.csv"
    meta_path=folder/f"{run_id}.json"
    decisions.to_csv(csv_path,index=False)
    meta={"id":run_id,"time_utc":datetime.now(timezone.utc).isoformat(),"scenario":scenario.as_dict(),
          "dataset_name":dataset_name,"source_kind":source_kind,"summary":summarize_decisions(decisions)}
    meta_path.write_text(json.dumps(meta,indent=2),encoding="utf-8")
    return csv_path,meta_path
