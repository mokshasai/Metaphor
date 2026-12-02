"""Honest cross-model comparison on the identical eligible holdout panel.

Report both conditional accuracy and an abstention-penalized accuracy.  A model
that predicts only one easy respondent must NOT rank above a broad model by
hiding its remaining abstentions.  No evaluated labels are used to fit a model.
"""
from __future__ import annotations
import pandas as pd
from .constants import EVAL_CHOICES
from .evaluation import prepare_labels
from .peer_models import normalize_predictions


def eligible_labels(labels: pd.DataFrame, verified_only: bool = True) -> pd.DataFrame:
    lab = prepare_labels(labels)
    if lab["agent_id"].duplicated().any():
        raise ValueError("Duplicate holdout agent_id entries")
    if verified_only:
        mask = lab["review_status"].eq("verified") & lab["reviewed_label"].isin(EVAL_CHOICES)
        return lab.loc[mask, ["agent_id", "reviewed_label"]].rename(columns={"reviewed_label": "target"}).copy()
    mask = lab["price_shock_label"].isin(EVAL_CHOICES)
    return lab.loc[mask, ["agent_id", "price_shock_label"]].rename(columns={"price_shock_label": "target"}).copy()


def benchmark_model(predictions: pd.DataFrame, labels: pd.DataFrame,
                    verified_only: bool = True, model_name: str = "candidate") -> dict:
    normalized = normalize_predictions(predictions, model_name=model_name)
    eligible = eligible_labels(labels, verified_only=verified_only)
    # Join only after predictions have been produced, never inject labels into profiles.
    merged = eligible.merge(normalized[["agent_id", "choice"]], on="agent_id", how="left", validate="one_to_one")
    n = len(merged)
    judged = merged["choice"].isin(EVAL_CHOICES) if n else pd.Series(dtype=bool)
    answered = int(judged.sum()) if n else 0
    matched = int((merged.loc[judged, "target"] == merged.loc[judged, "choice"]).sum()) if n else 0
    correct_full = matched/n if n else None
    selective = matched/answered if answered else None
    coverage = answered/n if n else None
    per_class = []
    for category in EVAL_CHOICES:
        relevant = merged[merged["target"] == category]
        support = len(relevant)
        correct = int(relevant["choice"].eq(category).sum())
        per_class.append({"label": category, "support": support,
                          "recall_all_eligible": correct/support if support else None})
    # Macro F1 over the four labels; unanswered predictions count as incorrect.
    f1s = []
    for category in EVAL_CHOICES:
        support = int(merged["target"].eq(category).sum())
        if support == 0:
            continue
        tp = int(((merged["target"] == category) & (merged["choice"] == category)).sum())
        fp = int(((merged["target"] != category) & (merged["choice"] == category)).sum())
        fn = int(((merged["target"] == category) & (merged["choice"] != category)).sum())
        f1s.append(2*tp/(2*tp+fp+fn) if tp+fp+fn else 0.0)
    unknown_ids = len(set(normalized["agent_id"]) - set(labels["agent_id"].astype(str)))
    return {
        "model_name": str(normalized["model_name"].iloc[0]),
        "label_quality": "verified" if verified_only else "preliminary (not validated)",
        "eligible": n, "responded": answered, "correct": matched,
        "abstained_or_missing": n-answered,
        "coverage": coverage, "selective_accuracy": selective,
        "accuracy_all_eligible": correct_full,
        "macro_f1_all_eligible": sum(f1s)/len(f1s) if f1s else None,
        "unknown_ids": unknown_ids,
        "per_class": per_class,
        "matched": merged,
    }


def benchmark_many(models: dict[str, pd.DataFrame], labels: pd.DataFrame,
                   verified_only: bool = True) -> tuple[pd.DataFrame, dict[str, dict]]:
    if not models:
        raise ValueError("Provide at least one predictions file")
    details = {}
    rows = []
    for name, predictions in models.items():
        result = benchmark_model(predictions, labels, verified_only=verified_only, model_name=name)
        details[name] = result
        rows.append({k: v for k, v in result.items() if k not in {"per_class", "matched"}})
    scoreboard = pd.DataFrame(rows)
    # Sort for convenience only. A tiny verified cohort is not a trustworthy winner.
    scoreboard = scoreboard.sort_values(["accuracy_all_eligible", "coverage"],
                                         ascending=[False, False], na_position="last").reset_index(drop=True)
    return scoreboard, details


def constant_baseline(agent_ids: list[str], choice: str = "keep") -> pd.DataFrame:
    """A priori fixed choice, unlike a leaked majority-on-test-label baseline."""
    if choice not in EVAL_CHOICES:
        raise ValueError("Invalid baseline choice")
    return pd.DataFrame({"agent_id": agent_ids, "choice": choice,
                         "model_name": "Always keep (fixed)",
                         "reason": "Predeclared constant baseline"})
