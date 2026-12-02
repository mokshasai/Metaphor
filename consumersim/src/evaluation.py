"""Evaluation of predictions against separately held-out stated-intention labels.

Only explicitly verified labels qualify for validated metrics. Unverified, heuristic
labels can be inspected as *exploratory* but must not be presented as accuracy evidence.
"""
from __future__ import annotations
import pandas as pd
from .constants import EVAL_CHOICES


def prepare_labels(labels: pd.DataFrame) -> pd.DataFrame:
    """Add explicit review columns for old pipeline exports without modifying originals."""
    if labels.empty:
        return pd.DataFrame(columns=["agent_id","price_shock_label","label_status","original_answer","review_status","reviewed_label"])
    data=labels.copy()
    if "review_status" not in data.columns:data["review_status"]="unreviewed"
    if "reviewed_label" not in data.columns:data["reviewed_label"]=""
    data["review_status"] = data["review_status"].replace("", "unreviewed")
    return data


def merge_eval(predictions: pd.DataFrame, labels: pd.DataFrame, reviewed_only: bool = True) -> pd.DataFrame:
    if predictions.empty or labels.empty:return pd.DataFrame()
    cols = ["agent_id","choice"]
    missing=[c for c in cols if c not in predictions.columns]
    if missing:raise ValueError(f"Predictions missing {missing}")
    lab=prepare_labels(labels)
    if reviewed_only:
        lab=lab[(lab["review_status"]=="verified") & (lab["reviewed_label"].isin(EVAL_CHOICES))].copy()
        lab["target"]=lab["reviewed_label"]
    else:
        lab=lab[lab["price_shock_label"].isin(EVAL_CHOICES)].copy()
        lab["target"]=lab["price_shock_label"]
    result=predictions[cols].merge(lab[["agent_id","target"]],on="agent_id",how="inner",validate="one_to_one")
    return result[result["choice"].isin(EVAL_CHOICES)].copy()


def score_predictions(predictions: pd.DataFrame, labels: pd.DataFrame, reviewed_only: bool = True) -> dict:
    total_labeled=int(((prepare_labels(labels)["review_status"]=="verified") & (prepare_labels(labels)["reviewed_label"].isin(EVAL_CHOICES))).sum()) if reviewed_only else int(prepare_labels(labels)["price_shock_label"].isin(EVAL_CHOICES).sum())
    merged=merge_eval(predictions,labels,reviewed_only=reviewed_only)
    # Predictions with 'uncertain' / 'not_exposed' are abstentions, not wrong guesses.
    # Show coverage explicitly so a model cannot inflate accuracy by abstaining often.
    predicted_ids = set(predictions["agent_id"].astype(str)) if not predictions.empty else set()
    if reviewed_only:
        qualified = prepare_labels(labels)
        qualified = qualified[(qualified["review_status"] == "verified") & (qualified["reviewed_label"].isin(EVAL_CHOICES))]
    else:
        qualified = prepare_labels(labels)
        qualified = qualified[qualified["price_shock_label"].isin(EVAL_CHOICES)]
    attempted = sum(str(pid) in predicted_ids for pid in qualified["agent_id"])
    coverage = len(merged) / total_labeled if total_labeled else None
    if merged.empty:
        return {"n":0,"eligible_labels":total_labeled,"attempted":attempted,
                "abstained_or_missing":total_labeled,"coverage":coverage,
                "accuracy":None,"macro_f1":None,
                "confusion":pd.DataFrame(0,index=EVAL_CHOICES,columns=EVAL_CHOICES),"merged":merged}
    truth=merged["target"]; pred=merged["choice"]
    accuracy=float((truth==pred).mean())
    f1s=[]
    for c in EVAL_CHOICES:
        tp=int(((truth==c)&(pred==c)).sum())
        fp=int(((truth!=c)&(pred==c)).sum())
        fn=int(((truth==c)&(pred!=c)).sum())
        if int((truth==c).sum())==0:continue
        f1s.append(2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0)
    confusion=pd.crosstab(truth,pred).reindex(index=EVAL_CHOICES,columns=EVAL_CHOICES,fill_value=0)
    return {"n":len(merged),"eligible_labels":total_labeled,"attempted":attempted,
            "abstained_or_missing":total_labeled-len(merged),"coverage":coverage,
            "accuracy":accuracy,"macro_f1":sum(f1s)/len(f1s) if f1s else None,
            "confusion":confusion,"merged":merged}


def review_progress(labels: pd.DataFrame) -> dict:
    lab=prepare_labels(labels)
    counts=lab["review_status"].value_counts().to_dict() if not lab.empty else {}
    return {"total":len(lab),"verified":int(counts.get("verified",0)),
            "excluded":int(counts.get("excluded",0)),"unreviewed":int(counts.get("unreviewed",0))}
