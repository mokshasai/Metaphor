"""AI Persona Playground for ConsumerSim.

Supports three persona sources:
  1. synthetic    - Generates 100-1,000 diverse synthetic consumer personas
  2. socsci210    - Randomly samples real social-science personas from Hugging Face socratesft/SocSci210
  3. company_data - Uses personas built from the user's uploaded CSV/XLSX/JSON dataset

Uses Google Gemini (backend GOOGLE_API_KEY) as the default simulation engine,
with explicit interview-planning fallback when the provider is unavailable.
An unavailable model never produces invented consumer sentiment.
"""
from __future__ import annotations

import json
import os
import random
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.google_ai import generate

HF_ROWS_API = "https://datasets-server.huggingface.co/rows"
SOCSCI_DATASET = "socratesft/SocSci210"

AGE_BANDS = ("18-24", "25-34", "35-44", "45-54", "55+")
BUDGET_TIERS = ("very limited", "limited", "moderate", "comfortable", "very comfortable")
SENSITIVITIES = ("price-first", "value-balanced", "quality-first", "convenience-driven", "brand-loyal")
CHANNELS = ("grocery/retail", "online/DTC", "convenience store", "membership club", "specialty shop")


def generate_synthetic_personas(count: int = 500, target_audience: str = "") -> tuple[list[dict], dict[str, Any]]:
    """Create `count` (100-1000) structured synthetic personas and return a representative sample + summary."""
    count = max(10, min(1000, int(count)))
    rng = random.Random()
    personas: list[dict] = []
    budget_counts: dict[str, int] = {b: 0 for b in BUDGET_TIERS}

    for idx in range(count):
        budget = rng.choices(BUDGET_TIERS, weights=[0.12, 0.24, 0.34, 0.22, 0.08], k=1)[0]
        age = rng.choice(AGE_BANDS)
        sens = rng.choice(SENSITIVITIES)
        chan = rng.choice(CHANNELS)
        budget_counts[budget] += 1
        personas.append({
            "persona_id": f"SYN-{idx + 1:04d}",
            "age_band": age,
            "budget": budget,
            "buying_style": sens,
            "primary_channel": chan,
            "target_context": target_audience[:120] if target_audience else "General consumer",
        })

    sample: list[dict] = []
    for tier in BUDGET_TIERS:
        matches = [p for p in personas if p["budget"] == tier]
        if matches:
            sample.append(rng.choice(matches))
    while len(sample) < min(6, len(personas)):
        sample.append(rng.choice(personas))

    summary = {
        "source": "synthetic",
        "total_personas": count,
        "budget_distribution": budget_counts,
        "sampled_for_llm": len(sample),
    }
    return sample, summary


def sample_socsci210_personas(count: int = 25, seed: int | None = None) -> tuple[list[dict], dict[str, Any]]:
    """Randomly sample personas from Hugging Face socratesft/SocSci210 via Datasets Server API."""
    count = max(5, min(100, int(count)))
    rng = random.Random(seed)
    offset = rng.randint(0, 5000)
    url = (
        f"{HF_ROWS_API}?dataset={SOCSCI_DATASET.replace('/', '%2F')}"
        f"&config=default&split=train&offset={offset}&length={count}"
    )

    rows: list[dict] = []
    try:
        req = Request(url, headers={"Accept": "application/json", "User-Agent": "ConsumerSim/1.0"})
        with urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            for item in payload.get("rows", []):
                r = item.get("row", {})
                rows.append({
                    "persona_id": f"SOC-{r.get('participant', item.get('row_idx', len(rows)))}",
                    "demographic": str(r.get("demographic", ""))[:220],
                    "study_context": str(r.get("study_id", ""))[:80],
                    "stimuli_preview": str(r.get("stimuli", ""))[:180],
                })
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        raise RuntimeError(f"Could not fetch random personas from Hugging Face {SOCSCI_DATASET}: {exc}") from exc

    if not rows:
        raise RuntimeError(f"No rows returned from Hugging Face {SOCSCI_DATASET}")

    sample = rng.sample(rows, min(6, len(rows)))
    summary = {
        "source": "socsci210",
        "dataset": SOCSCI_DATASET,
        "random_offset": offset,
        "total_personas": len(rows),
        "sampled_for_llm": len(sample),
    }
    return sample, summary


def personas_from_company_data(profiles: list[dict]) -> tuple[list[dict], dict[str, Any]]:
    """Build clean persona inputs from the user's uploaded dataset."""
    if not profiles:
        raise ValueError("No profiles found in the selected company dataset")
    rng = random.Random()
    picked = profiles if len(profiles) <= 6 else rng.sample(profiles, 6)
    safe_sample = []
    for p in picked:
        safe_sample.append({
            "persona_id": str(p.get("agent_id", "CUST")),
            "budget": str(p.get("budget", "unknown")),
            "drinks_per_week": p.get("drinks_per_week"),
            "sugar_preference": p.get("sugar_preference"),
            "brands": p.get("brands"),
            "motivation": str(p.get("motivation", ""))[:140],
        })
    summary = {
        "source": "company_data",
        "total_personas": len(profiles),
        "sampled_for_llm": len(safe_sample),
    }
    return safe_sample, summary


def _fallback_report(idea: str, target_audience: str, sample: list[dict], meta: dict[str, Any], reason: str) -> dict[str, Any]:
    """Structured panel fallback when Gemini API is temporarily unavailable or unconfigured."""
    return {
        "idea": idea, "target_audience": target_audience, "panel_meta": meta,
        "model": None, "engine": "research_plan",
        "executive_summary": "No AI reactions were generated. Use the questions below to prepare real customer research.",
        "sentiment_breakdown": {"adopt_pct": None, "hesitant_pct": None, "reject_pct": None},
        "top_objections": [],
        "recommended_experiments": [
            f"Show this offer to target customers: {idea}. Ask what they understand and what is unclear.",
            "Ask about their last actual purchase and the alternatives they considered.",
            "Record actual choices and follow-up commitments separately from positive comments.",
        ],
        "persona_reactions": [],
        "methodology_note": "AI was unavailable or unconfigured. No adoption estimate or simulated customer evidence is available.",
    }


def run_playground_simulation(
    *,
    idea: str,
    source: str,
    panel_size: int = 500,
    target_audience: str = "",
    company_profiles: list[dict] | None = None,
    api_key: str,
    model: str = "",
) -> dict[str, Any]:
    """Run the Gemini-powered AI Playground simulation and return a structured report."""
    idea = idea.strip()
    if len(idea) < 4:
        raise ValueError("Please describe your business idea or decision (at least 4 characters)")

    if source == "synthetic":
        sample, meta = generate_synthetic_personas(panel_size, target_audience)
    elif source == "socsci210":
        sample, meta = sample_socsci210_personas(min(panel_size, 100))
    elif source == "company_data":
        sample, meta = personas_from_company_data(company_profiles or [])
    else:
        raise ValueError("Unknown persona source; choose 'synthetic', 'socsci210', or 'company_data'")

    if not api_key:
        return _fallback_report(idea, target_audience, sample, meta, "GOOGLE_API_KEY not set on backend")

    schema = {
        "type": "object",
        "properties": {
            "executive_summary": {"type": "string"},
            "adopt_pct": {"type": "integer"},
            "hesitant_pct": {"type": "integer"},
            "reject_pct": {"type": "integer"},
            "top_objections": {"type": "array", "items": {"type": "string"}},
            "recommended_experiments": {"type": "array", "items": {"type": "string"}},
            "persona_reactions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "persona_id": {"type": "string"},
                        "segment": {"type": "string"},
                        "stance": {"type": "string", "enum": ["adopt", "hesitant", "reject"]},
                        "reaction": {"type": "string"},
                        "key_objection": {"type": "string"},
                        "validation_question": {"type": "string"},
                    },
                    "required": ["persona_id", "segment", "stance", "reaction", "key_objection", "validation_question"],
                },
            },
        },
        "required": [
            "executive_summary",
            "adopt_pct",
            "hesitant_pct",
            "reject_pct",
            "top_objections",
            "recommended_experiments",
            "persona_reactions",
        ],
    }

    system_prompt = (
        "You are ConsumerSim, an AI consumer-research playground for startup founders and product teams. "
        "Simulate how each provided persona would realistically react to the proposed business idea, pricing move, or product. "
        "Be candid, realistic, and specific about price sensitivity, switching friction, and skepticism. "
        "Ensure adopt_pct + hesitant_pct + reject_pct = 100. "
        "Frame findings as exploratory directional insight—never claim empirical market proof."
    )
    user_prompt = json.dumps(
        {
            "business_idea": idea,
            "target_audience": target_audience or "General target customers",
            "panel_meta": meta,
            "personas_to_simulate": sample,
        },
        ensure_ascii=False,
    )

    preferred = model.strip() or os.environ.get("GOOGLE_MODEL", "").strip()
    candidates = [m for m in [preferred, "gemini-flash-latest", "gemini-2.5-pro"] if m]
    last_err = ""

    for cand in candidates:
        try:
            raw = generate(
                api_key,
                cand,
                system_prompt,
                user_prompt,
                response_schema=schema,
                max_output_tokens=1400,
                temperature=0.35,
            )
            parsed = json.loads(raw)
            total = max(1, int(parsed["adopt_pct"]) + int(parsed["hesitant_pct"]) + int(parsed["reject_pct"]))
            adopt = round(int(parsed["adopt_pct"]) * 100 / total)
            hesitant = round(int(parsed["hesitant_pct"]) * 100 / total)
            reject = max(0, 100 - adopt - hesitant)

            return {
                "idea": idea,
                "target_audience": target_audience,
                "panel_meta": meta,
                "model": cand,
                "engine": "gemini",
                "executive_summary": parsed["executive_summary"],
                "sentiment_breakdown": {
                    "adopt_pct": adopt,
                    "hesitant_pct": hesitant,
                    "reject_pct": reject,
                },
                "top_objections": parsed.get("top_objections", [])[:4],
                "recommended_experiments": parsed.get("recommended_experiments", [])[:4],
                "persona_reactions": parsed.get("persona_reactions", []),
                "methodology_note": (
                    f"Exploratory AI persona simulation ({cand}). "
                    "Use this report to sharpen positioning and design real-world customer tests—not as a statistical forecast."
                ),
            }
        except Exception as exc:
            last_err = type(exc).__name__

    return _fallback_report(idea, target_audience, sample, meta, f"Gemini unavailable ({last_err}); showing panel heuristic")
