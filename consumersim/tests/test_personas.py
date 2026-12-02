"""Persona generation invariants: traceability, determinism, and target-label isolation."""
import json
from pathlib import Path
import pandas as pd
import pytest
from src.personas import create_persona, personas_from_profiles, write_personas, export_segment_summary
from src.storage import load_bundle
from scripts.build_personas import run as build_personas

ROOT=Path(__file__).resolve().parents[1]


def profile(**kwargs):
    p={"agent_id":"toy_001", "budget":"limited", "drinks_per_week":7,
        "brands":"Monster and Ghost", "sugar_preference":"sugar_free",
        "typical_price_usd_per_serving":3.0,"max_price_usd_per_serving":3.25,
        "motivation":"For workouts", "activities":"gym", "favorite_products":"Monster 16oz", "discount_behavior":"Deals sometimes change what I buy"}
    p.update(kwargs)
    return p


def test_grounded_persona():
    x=create_persona(profile())
    assert x["agent_id"]=="toy_001"
    assert "limited_budget" in x["segments"]
    assert "frequent_consumer" in x["segments"]
    assert "sugar_free_preference" in x["segments"]
    assert "tight_price_headroom" in x["segments"]
    assert "fitness_context" in x["segments"]
    assert "Monster" in x["summary"]
    assert any(e["field"]=="budget" for e in x["evidence"])
    assert x==create_persona(profile())


def test_missing_stays_unknown():
    x=create_persona({"agent_id":"minimal"})
    assert "budget" in x["unknowns"]
    assert "weekly consumption rate" in x["unknowns"]
    assert "college student" not in json.dumps(x).lower()


def test_label_leakage_fails_closed():
    for key in ("price_shock_label","original_answer","reviewed_label","price_increase_25"):
        with pytest.raises(ValueError,match="held-out"):
            create_persona(profile(**{key:"switch"}))


def test_generated_personas_do_not_depend_on_embedded_survey_data(tmp_path):
    from scripts.make_demo import main as make_demo
    make_demo(tmp_path, n=12)
    bundle = load_bundle(tmp_path, kind="synthetic")
    personas = personas_from_profiles(bundle.profiles)
    assert len(personas) == 12
    assert all("price_shock_label" not in json.dumps(p) for p in personas)


def test_export_and_segments(tmp_path):
    ps=[profile(), profile(agent_id="toy_002", budget="comfortable",drinks_per_week=0)]
    n=write_personas(ps,tmp_path/"personas.jsonl")
    assert n==2
    assert len((tmp_path/"personas.jsonl").read_text().splitlines())==2
    result=export_segment_summary(personas_from_profiles(ps))
    assert any(x["segment"]=="limited_budget" and x["count"]==1 for x in result)


def test_cli_end_to_end(tmp_path):
    from shutil import copyfile
    from scripts.make_demo import main as make_demo
    make_demo(tmp_path, n=14)
    n,segs=build_personas(tmp_path)
    assert n==14 and segs>=1
    assert (tmp_path/"persona_segments.csv").exists()
