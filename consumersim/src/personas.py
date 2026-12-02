"""Evidence-grounded persona creation for ConsumerSim.

A persona is a compact, deterministic rendering of one *survey profile*, not
an independently trained neural agent or a psychological diagnosis. Every trait
has a traceable profile field. Crucially, the held-out price-shock answer must
never enter this module, and missing traits must stay unknown.
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Iterable

from .brands import brand_tags

# Do not include target-label keys, free-form demographic guesses, or timestamps.
SAFE_PROFILE_KEYS = (
    "agent_id", "budget", "drinks_per_week", "sugar_preference",
    "typical_price_usd_per_serving", "max_price_usd_per_serving",
    "activities", "motivation", "skip_reason", "brands", "favorite_products",
    "likes", "unavailable_alternative", "purchase_location", "discount_behavior",
)
FORBIDDEN_KEYS = frozenset({"price_increase_25", "price_shock_label", "original_answer", "reviewed_label", "label_status"})


def _str(profile: dict, key: str, maximum: int = 140) -> str:
    val = profile.get(key)
    return str(val).strip()[:maximum] if val is not None and str(val).strip() else ""


def _value(profile: dict, key: str) -> float | None:
    try:
        x = float(profile.get(key))
        return x if 0 <= x < 1000 else None
    except (ValueError, TypeError):
        return None


def _evidence(evidence: list[dict], field: str, observation: str, profile: dict) -> None:
    source = _str(profile, field)
    if source:
        evidence.append({"field": field, "observation": observation, "source_excerpt": source})


def create_persona(profile: dict) -> dict:
    """Generate a reproducible, auditable persona from profile fields only.

    Labels represent descriptions of *self-reported* tendencies. They do not
    measure actual purchasing outcomes or imply causal effects.
    """
    if any(k in profile for k in FORBIDDEN_KEYS):
        raise ValueError("Persona input contains held-out evaluation fields; remove target labels before proceeding")
    pid = str(profile.get("agent_id") or "unknown")
    segments: list[str] = []
    evidence: list[dict] = []
    statements: list[str] = []
    unknowns: list[str] = []

    budget = _str(profile, "budget")
    weekly = _value(profile, "drinks_per_week")
    typical = _value(profile, "typical_price_usd_per_serving")
    ceiling = _value(profile, "max_price_usd_per_serving")
    sugar = _str(profile, "sugar_preference")
    brands = brand_tags(profile)

    if budget:
        statements.append(f"Reported discretionary budget: {budget}.")
        _evidence(evidence, "budget", "Self-reported budget category", profile)
        if budget.lower() in {"limited", "very limited"}:
            segments.append("limited_budget")
    else:
        unknowns.append("budget")
    if weekly is not None:
        statements.append(f"Parsed consumption frequency: approximately {weekly:g} servings/week.")
        evidence.append({"field": "drinks_per_week", "observation": "Parsed frequency, not an observed transaction", "source_excerpt": str(weekly)})
        if weekly >= 5:
            segments.append("frequent_consumer")
        elif weekly <= 1:
            segments.append("infrequent_consumer")
    else:
        unknowns.append("weekly consumption rate")
    if brands:
        statements.append("Explicitly mentioned brands: " + ", ".join(brands) + ".")
        _evidence(evidence, "brands", "Named brands in response", profile)
    else:
        unknowns.append("recognizable brand mentions")
    if sugar:
        statements.append(f"Reported product preference: {sugar.replace('_',' ')}.")
        _evidence(evidence, "sugar_preference", "Explicit sugar preference", profile)
        if sugar == "sugar_free":
            segments.append("sugar_free_preference")
    else:
        unknowns.append("sugar preference")

    if typical is not None:
        statements.append(f"Parsed typical single-serving spend: ${typical:.2f}.")
        evidence.append({"field": "typical_price_usd_per_serving", "observation": "Parsed single-serving price", "source_excerpt": str(typical)})
    if ceiling is not None:
        statements.append(f"Stated maximum comparable price: ${ceiling:.2f} per serving.")
        evidence.append({"field": "max_price_usd_per_serving", "observation": "Parsed stated ceiling", "source_excerpt": str(ceiling)})
    if typical is None or ceiling is None:
        unknowns.append("comparable typical and maximum price pair")
    if typical is not None and ceiling is not None and typical > 0:
        # Descriptive threshold only; do not infer the outcome of a 25% shock.
        if ceiling <= typical * 1.10:
            segments.append("tight_price_headroom")
            evidence.append({"field": "max_price_usd_per_serving", "observation": "Ceiling within 10% of typical spend", "source_excerpt": str(ceiling)})
        elif ceiling >= typical * 1.50:
            segments.append("wide_price_headroom")
            evidence.append({"field": "max_price_usd_per_serving", "observation": "Ceiling >= 150% of typical spend", "source_excerpt": str(ceiling)})

    motivation = _str(profile, "motivation", 360).lower()
    activities = _str(profile, "activities", 360).lower()
    if re.search(r"\b(gym|workout|work out|exercise|fitness|training|pre.?workout)\b", motivation + " " + activities):
        segments.append("fitness_context")
        _evidence(evidence, "motivation", "Fitness/workout mentioned", profile)
        _evidence(evidence, "activities", "Fitness/workout mentioned", profile)
    if re.search(r"\b(study|studying|schoolwork|exam|class|homework)\b", motivation + " " + activities):
        segments.append("study_context")
        _evidence(evidence, "motivation", "Studying mentioned", profile)
        _evidence(evidence, "activities", "Studying mentioned", profile)
    if re.search(r"\b(deal|discount|coupon|promo|sale|2 for|bulk|bogo)\b", _str(profile, "discount_behavior", 500).lower()):
        segments.append("promotion_mentioned")
        _evidence(evidence, "discount_behavior", "Discussed discounts/deals; direction of effect not assumed", profile)
    if re.search(r"\b(convenien|gas station|nearby|close|time|on the go|store)\b", (_str(profile, "purchase_location", 300)+" "+_str(profile,"skip_reason",300)).lower()):
        segments.append("convenience_context")
        _evidence(evidence, "purchase_location", "Purchase context mentioned", profile)
        _evidence(evidence, "skip_reason", "Availability or time mentioned", profile)

    if _str(profile, "motivation"):
        statements.append("Reported reason(s): " + _str(profile, "motivation", 180) + ".")
    if _str(profile, "favorite_products"):
        statements.append("Named favorites: " + _str(profile, "favorite_products", 150) + ".")
    if _str(profile, "unavailable_alternative"):
        statements.append("Stock-out response: " + _str(profile, "unavailable_alternative", 150) + ".")
    if not segments:
        segments.append("unsegmented")

    name = " / ".join(s.replace("_", " ").title() for s in segments[:2])
    # A limited-length statement summary can be displayed directly to users.
    return {
        "agent_id": pid,
        "persona_title": name + " Consumer",
        "summary": " ".join(statements) if statements else "Insufficient survey details for a descriptive persona.",
        "segments": sorted(set(segments)),
        "evidence": evidence,
        "unknowns": sorted(set(unknowns)),
        "method": "deterministic_survey_grounded_v1",
        "warning": "Self-reported preferences only; not a measured individual behavioral model.",
    }


def personas_from_profiles(profiles: Iterable[dict]) -> list[dict]:
    return [create_persona(p) for p in profiles]


def write_personas(profiles: Iterable[dict], destination: str | Path) -> int:
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    personas = personas_from_profiles(profiles)
    with path.open("w", encoding="utf-8") as f:
        for persona in personas:
            f.write(json.dumps(persona, ensure_ascii=False) + "\n")
    return len(personas)


def export_segment_summary(personas: Iterable[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for p in personas:
        for segment in p["segments"]:
            counts[segment] = counts.get(segment, 0) + 1
    return [{"segment": k, "count": v} for k, v in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
