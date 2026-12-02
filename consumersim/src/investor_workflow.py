"""Investor-story workflow: evidence-based panels -> hypothetical 6-month shock -> signals.

This module contains no Streamlit code or network access. It intentionally avoids
turning reweighted survey profiles into supposed independent synthetic people.
The default is a *transparent heuristic stress test*, NOT a behavioral forecast.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from math import isfinite
from typing import Iterable

import pandas as pd

from .agents import _alternative_available, float_or_none
from .brands import brand_tags

MONTH_WEEKS = 52.0 / 12.0
PANEL_NAMES = (
    "Core brand buyers",
    "Value-focused alternatives",
    "Competitive brand buyers",
    "Unclassified / other",
)


@dataclass(frozen=True)
class MarketShock:
    """Researcher-adjustable hypotheses, not observed or fitted effects."""

    target_brand: str = "Monster"
    target_price_pct: float = 18.0
    rival_price_pct: float = 12.0
    discretionary_squeeze_pct: float = 15.0
    commodity_cost_pct: float = 10.0
    months: int = 6
    reference_price: float = 3.0
    reduced_quantity_factor: float = 0.70
    target_category_share: float = 0.60

    def __post_init__(self):
        if not self.target_brand.strip():
            raise ValueError("Target brand required")
        for key in ("target_price_pct", "rival_price_pct", "discretionary_squeeze_pct", "commodity_cost_pct"):
            if not -80.0 <= getattr(self, key) <= 150.0:
                raise ValueError(f"{key} outside supported shock range")
        if not 1 <= self.months <= 12:
            raise ValueError("months must be 1..12")
        if not 0.1 <= self.reference_price <= 30:
            raise ValueError("reference price outside bounds")
        if not 0 <= self.reduced_quantity_factor <= 1:
            raise ValueError("quantity factor must be between 0 and 1")
        if not 0 <= self.target_category_share <= 1:
            raise ValueError("category share must be between 0 and 1")

    def as_dict(self):
        return asdict(self)


def panel_for(profile: dict, target_brand: str) -> str:
    """Mutually exclusive panel assignment, based only on *reported* fields.

    Brand mentions are NOT purchase transactions or evidence of lifelong loyalty.
    Hierarchy: mentions selected brand > limited budget > other brand mentions > unknown.
    """
    tags = brand_tags(profile)
    if target_brand.casefold() in {b.casefold() for b in tags}:
        return PANEL_NAMES[0]
    if str(profile.get("budget") or "").strip().lower() in {"very limited", "limited"}:
        return PANEL_NAMES[1]
    if tags:
        return PANEL_NAMES[2]
    return PANEL_NAMES[3]


def panel_summary(profiles: Iterable[dict], target_brand: str) -> pd.DataFrame:
    profiles = list(profiles)
    frame = pd.DataFrame([{
        "panel": name,
        "survey_profiles": sum(panel_for(p, target_brand) == name for p in profiles),
        "definition": {
            PANEL_NAMES[0]: f"Explicitly mentions {target_brand}; not verified exclusive or loyal buyer.",
            PANEL_NAMES[1]: f"Does not mention {target_brand}; self-reports limited/very limited budget.",
            PANEL_NAMES[2]: f"Does not mention {target_brand}; mentions another recognized energy drink brand.",
            PANEL_NAMES[3]: "Insufficient matching brand or budget evidence.",
        }[name],
    } for name in PANEL_NAMES])
    return frame


def _budget_factor(budget: str) -> float:
    # A disclosed, hypothetical translation of spending squeeze to price tolerance.
    return {
        "very limited": 1.0,
        "limited": 0.85,
        "moderate": 0.60,
        "comfortable": 0.35,
        "very comfortable": 0.20,
    }.get(budget.strip().lower(), 0.60)


def _decision(profile: dict, shock: MarketShock, month: int) -> dict:
    """Classify only directly exposed core buyers; rivals' decisions remain unknown.

    A price ceiling can trigger substitution but does not prove a purchase. 
    Category expenditure and rival demand are unmeasured, so no cross-brand lift.
    """
    if panel_for(profile, shock.target_brand) != PANEL_NAMES[0]:
        return {"choice": "outside_target", "reason": "No explicit target-brand mention; conversion to target is not inferred.",
                "reference_price_used": False, "base_price": None, "scenario_price": None,
                "effective_ceiling": None}
    typical = float_or_none(profile.get("typical_price_usd_per_serving"))
    reference_used = typical is None
    base = shock.reference_price if typical is None else typical
    after = base * (1 + shock.target_price_pct / 100)
    ceiling = float_or_none(profile.get("max_price_usd_per_serving"))
    if ceiling is None or ceiling <= 0:
        return {"choice": "uncertain", "reason": "No comparable stated maximum per-serving price.",
                "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
                "effective_ceiling": None}
    # Budget shock gradually intensifies across the simulated months.
    squeeze_share = (shock.discretionary_squeeze_pct / 100) * (month / shock.months)
    tolerance = ceiling * max(0.0, 1.0 - _budget_factor(str(profile.get("budget") or "")) * squeeze_share)
    alternate = _alternative_available(profile)
    if after > tolerance:
        if alternate is True and shock.rival_price_pct >= shock.target_price_pct:
            return {"choice": "uncertain", "reason": "Ceiling breached but rival prices rose at least as much; no verified cheaper alternative price.",
                    "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
                    "effective_ceiling": tolerance}
        if alternate is True:
            return {"choice": "switch", "reason": "Scenario price exceeds adjusted price ceiling; alternative named and target percentage increase exceeds rival percentage increase (assumed relative pricing).",
                    "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
                    "effective_ceiling": tolerance}
        if alternate is False:
            return {"choice": "stop", "reason": "Scenario price exceeds adjusted ceiling; respondent stated no alternative.",
                    "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
                    "effective_ceiling": tolerance}
        return {"choice": "uncertain", "reason": "Price exceeds adjusted ceiling but substitute availability is unclear.",
                "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
                "effective_ceiling": tolerance}
    if squeeze_share * _budget_factor(str(profile.get("budget") or "")) >= 0.08:
        return {"choice": "buy_less", "reason": "Explicit budget-squeeze assumption reduces units despite price remaining within ceiling.",
                "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
                "effective_ceiling": tolerance}
    return {"choice": "keep", "reason": "Adjusted per-serving price remains within stated maximum.",
            "reference_price_used": reference_used, "base_price": base, "scenario_price": after,
            "effective_ceiling": tolerance}


def run_stress_test(profiles: list[dict], shock: MarketShock,
                    panel_sizes: dict[str, int] | None = None) -> pd.DataFrame:
    """Produce per-profile monthly trajectories with optional *scenario reweighting*.

    panel_sizes don't generate independent personas. They only multiply each observed
    profile's influence, and empty panels remain empty. A baseline volume requires an
    observed/parsable drinks-per-week figure; unknown volumes are excluded.
    """
    if not profiles:
        raise ValueError("No profiles provided")
    if len({p.get("agent_id") for p in profiles}) != len(profiles):
        raise ValueError("Duplicate profile IDs")
    panel_sizes = panel_sizes or {}
    counts = panel_summary(profiles, shock.target_brand).set_index("panel")["survey_profiles"].to_dict()
    rows = []
    for month in range(1, shock.months + 1):
        for profile in profiles:
            panel = panel_for(profile, shock.target_brand)
            n = counts[panel]
            target_size = panel_sizes.get(panel, n)
            if not isinstance(target_size, (int, float)) or not isfinite(float(target_size)) or target_size < 0:
                raise ValueError("Panel reweighting sizes must be nonnegative finite numbers")
            scale = float(target_size) / n if n else 0.0
            response = _decision(profile, shock, month)
            choice = response["choice"]
            freq = float_or_none(profile.get("drinks_per_week"))
            # Shares are a disclosed modeling assumption; brand-by-brand purchases aren't collected.
            before = (freq * MONTH_WEEKS * shock.target_category_share
                      if freq is not None and panel == PANEL_NAMES[0] else None)
            retention = {"keep": 1.0, "buy_less": shock.reduced_quantity_factor,
                         "switch": 0.0, "stop": 0.0}.get(choice)
            after = (before * retention if before is not None and retention is not None else None)
            rows.append({
                "agent_id": str(profile.get("agent_id", "unknown")),
                "month": month, "panel": panel, "panel_weight": scale,
                "choice": choice, "reason": response["reason"],
                "baseline_target_units": before, "scenario_target_units": after,
                "reference_price_used": response["reference_price_used"],
                "base_price": response["base_price"], "scenario_price": response["scenario_price"],
                "effective_ceiling": response["effective_ceiling"],
            })
    return pd.DataFrame(rows)


def monthly_signals(decisions: pd.DataFrame) -> pd.DataFrame:
    """Score only core cases with observed volume and non-abstaining decisions."""
    if decisions.empty:
        raise ValueError("Missing decisions")
    rows = []
    for month, frame in decisions.groupby("month", sort=True):
        core = frame[(frame["panel"] == PANEL_NAMES[0]) & (frame["panel_weight"] > 0)].copy()
        known = core[core["baseline_target_units"].notna() & core["scenario_target_units"].notna()].copy()
        baseline_known = (known["baseline_target_units"] * known["panel_weight"]).sum()
        after_known = (known["scenario_target_units"] * known["panel_weight"]).sum()
        all_baseline = (core["baseline_target_units"].fillna(0) * core["panel_weight"]).sum()
        volume_ratio = float(after_known / baseline_known) if baseline_known > 0 else None
        known_pop = float(known["panel_weight"].sum())
        total_pop = float(core["panel_weight"].sum())
        switch_pop = float(known.loc[known["choice"] == "switch", "panel_weight"].sum())
        rows.append({
            "month": int(month), "core_profiles": len(core),
            "eligible_profiles": len(known), "weighted_core": total_pop,
            "weighted_eligible": known_pop,
            "coverage_pct": (100 * known_pop / total_pop) if total_pop else 0.0,
            "volume_coverage_pct": (100 * baseline_known / all_baseline) if all_baseline > 0 else 0.0,
            "volume_ratio": volume_ratio,
            "volume_delta_pct": (100 * (volume_ratio - 1)) if volume_ratio is not None else None,
            "switch_share_pct": 100 * switch_pop / known_pop if known_pop else None,
            "weighted_base_units": float(baseline_known),
            "weighted_after_units": float(after_known),
        })
    return pd.DataFrame(rows)


def outcome_by_panel(decisions: pd.DataFrame, month: int) -> pd.DataFrame:
    df = decisions[decisions["month"] == month]
    if df.empty:
        return pd.DataFrame(columns=["panel", "choice", "scenario_weight"])
    return df.groupby(["panel", "choice"], as_index=False, sort=False)["panel_weight"].sum().rename(columns={"panel_weight":"scenario_weight"})


def company_sensitivity(monthly: pd.DataFrame, shock: MarketShock,
                        baseline_monthly_units_m: float = 10.0,
                        net_revenue_per_unit: float = 3.0,
                        baseline_variable_cost_per_unit: float = 1.40) -> pd.DataFrame:
    """Illustrative company economics, proportional to *covered* core volume only.

    The model assumes the company's units move in proportion to surveyed core
    buyers under the selected scenario; it does NOT estimate real market revenue.
    """
    if any(not isfinite(float(v)) or v < 0 for v in
           (baseline_monthly_units_m, net_revenue_per_unit, baseline_variable_cost_per_unit)):
        raise ValueError("Company assumptions must be nonnegative finite numbers")
    result = []
    after_unit_price = net_revenue_per_unit * (1 + shock.target_price_pct / 100)
    after_unit_cost = baseline_variable_cost_per_unit * (1 + shock.commodity_cost_pct / 100)
    for rec in monthly.to_dict("records"):
        ratio = rec["volume_ratio"]
        after_units = baseline_monthly_units_m * ratio if ratio is not None else None
        before_revenue = baseline_monthly_units_m * net_revenue_per_unit
        after_revenue = after_units * after_unit_price if after_units is not None else None
        before_margin = baseline_monthly_units_m * (net_revenue_per_unit - baseline_variable_cost_per_unit)
        after_margin = after_units * (after_unit_price - after_unit_cost) if after_units is not None else None
        result.append({
            "month": rec["month"], "volume_ratio": ratio,
            "before_units_m": baseline_monthly_units_m, "after_units_m": after_units,
            "revenue_before_m": before_revenue, "revenue_after_m": after_revenue,
            "contribution_before_m": before_margin, "contribution_after_m": after_margin,
            "revenue_change_pct": (100 * (after_revenue / before_revenue - 1)) if after_revenue is not None and before_revenue > 0 else None,
            "contribution_change_m": (after_margin - before_margin) if after_margin is not None else None,
        })
    return pd.DataFrame(result)


def analyst_questions(shock: MarketShock, last_signal: dict, last_finance: dict) -> list[dict]:
    """Generate evidence-aware *questions for practice*, not actual analyst forecasts."""
    change = last_signal.get("volume_delta_pct")
    text = f"{change:+.1f}%" if change is not None and pd.notna(change) else "not estimable"
    coverage = last_signal.get("coverage_pct", 0.0)
    rev_change = last_finance.get("revenue_change_pct")
    rev_text = f"{rev_change:+.1f}%" if rev_change is not None and pd.notna(rev_change) else "not estimable"
    return [
        {"theme": "Pricing power", "question": f"With {shock.target_brand} prices up {shock.target_price_pct:g}%, how much switching or reduced consumption do you expect?",
         "prepare": f"Stress-test result: covered core-volume change {text}. Explain that this is conditional on stated price ceilings, not measured market elasticity."},
        {"theme": "Inflation and competitive position", "question": f"If competitors raise prices by {shock.rival_price_pct:g}%, why should consumers trade down rather than stay in the category?",
         "prepare": "Clarify rival prices, discount depth, and actual substitution paths. The survey does not establish competitors' real purchase volumes."},
        {"theme": "Margins under input-cost pressure", "question": f"Can margin hold if unit costs rise {shock.commodity_cost_pct:g}% while discretionary budgets tighten?",
         "prepare": f"Illustrative revenue sensitivity is {rev_text} under user-entered unit economics. Disclose the cost and volume assumptions."},
        {"theme": "Evidence and uncertainty", "question": "How robust are these consumer segments, and which parts of the scenario are supported by actual behavior?",
         "prepare": f"The evaluated core-profile coverage is {coverage:.1f}% for this stress run. Responses are convenience-sample stated intentions, not verified transactions."},
        {"theme": "Management follow-up", "question": "What new evidence would change your investment thesis before the next earnings call?",
         "prepare": "Request actual retailer volume, price and promotion history, segment sampling weights, and controlled real-world purchase outcomes."},
    ]
