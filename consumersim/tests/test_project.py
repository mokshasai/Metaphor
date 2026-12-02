"""Meaningful end-to-end and unit tests, using only local deterministic models."""
from __future__ import annotations
import csv,json
from pathlib import Path
import pytest
from src.storage import load_bundle
from src.agents import RulesAgent,ChatModelAgent
from src.scenarios import Scenario
from src.simulation import run_simulation,summarize_decisions,save_run
from src.evaluation import score_predictions,prepare_labels,review_progress
from src.brands import brand_tags,is_exposed
from src.insights import coverage
from src.finance import FinanceAssumptions
from src.pipeline import budget,frequency,price,label,create
from scripts.make_demo import main as make_demo

ROOT=Path(__file__).resolve().parents[1]

def sample_profile(**overrides):
    p={"agent_id":"sample1","budget":"limited","drinks_per_week":3,
       "typical_price_usd_per_serving":3.0,"max_price_usd_per_serving":3.2,
       "brands":"Monster 100%","favorite_products":"Monster 16oz","unavailable_alternative":"I buy C4 instead",
       "discount_behavior":"Discounts make me buy more","sugar_preference":"regular"}
    p.update(overrides)
    return p


def test_original_schema_parsers():
    assert budget(" Moderate ")=="moderate"
    assert frequency("8 a month")[0]==round(8*12/52,3)
    assert frequency("3")[0] is None
    assert price("$3.50 per can")[0]==3.5
    assert price("$30 for a container")[0] is None
    assert label("I might switch")[0] is None


def test_schema_fail_closed(tmp_path):
    file=tmp_path/"invalid.csv"
    file.write_text("name,age\n1,21",encoding="utf-8")
    with pytest.raises(ValueError,match="Unexpected Google Form schema"):
        create(file,tmp_path/"output")


def test_create_from_uploaded_survey(tmp_path):
    p=ROOT.parent/"Energy Drink Consumption Information (Responses).xlsx"
    if not p.exists():pytest.skip("Original survey not included in public code package")
    create(p,tmp_path/"processed")
    bundle=load_bundle(tmp_path/"processed",name="survey")
    assert bundle.count==76
    assert bundle.labels.shape[0]==76
    assert "price_shock_label" not in bundle.features.columns
    assert all("price_increase_25" not in p and "price_shock_label" not in p and "original_answer" not in p for p in bundle.profiles)
    assert len({p["agent_id"] for p in bundle.profiles})==76


def test_demo_is_explicitly_synthetic(tmp_path):
    make_demo(tmp_path, n=14)
    demo=load_bundle(tmp_path,name="test",kind="synthetic")
    assert demo.count==14
    assert all(p["agent_id"].startswith("demo_") for p in demo.profiles)
    assert all(a.startswith("synthetic") for a in demo.labels["label_status"])
    assert coverage(demo.profiles)["count"]==14


def test_rules_price_shock_with_substitute():
    p=sample_profile()
    d=RulesAgent().predict(p,Scenario())
    assert d.choice=="switch" and d.affected
    assert d.scenario_price==3.75
    assert not d.used_fallback_price


def test_rules_no_substitute_and_price_ceiling():
    p=sample_profile(unavailable_alternative="nothing")
    assert RulesAgent().predict(p,Scenario()).choice=="stop"


def test_rules_ambiguous_price_is_not_faked():
    p=sample_profile(typical_price_usd_per_serving=None,max_price_usd_per_serving=None)
    d=RulesAgent().predict(p,Scenario())
    assert d.choice=="uncertain" and d.used_fallback_price


def test_rules_new_flavor_unknown():
    assert RulesAgent().predict(sample_profile(),Scenario(event="new_flavor")).choice=="uncertain"


def test_rules_brand_exposure():
    assert "Monster" in brand_tags(sample_profile())
    assert is_exposed(sample_profile(),"Monster")
    assert not is_exposed(sample_profile(),"Red Bull")
    d=RulesAgent().predict(sample_profile(),Scenario(target_brand="Red Bull"))
    assert d.choice=="not_exposed" and not d.affected


def test_batch_reproducible_and_save(tmp_path):
    profiles=[sample_profile(agent_id="x"),sample_profile(agent_id="y",unavailable_alternative="nothing")]
    scenario=Scenario()
    a=run_simulation(profiles,scenario,RulesAgent())
    b=run_simulation(profiles,scenario,RulesAgent())
    assert a.equals(b)
    summary=summarize_decisions(a)
    assert summary["total"]==2 and summary["counts"]=={"switch":1,"stop":1}
    csv_path,json_path=save_run(tmp_path,a,scenario,"unit test","synthetic")
    assert csv_path.exists() and json_path.exists()
    assert json.loads(json_path.read_text())["summary"]["total"]==2


def test_label_review_separates_provisional_and_verified():
    import pandas as pd
    predictions=pd.DataFrame([{"agent_id":"x","choice":"switch"},{"agent_id":"y","choice":"stop"},{"agent_id":"z","choice":"uncertain"}])
    labels=pd.DataFrame([{"agent_id":"x","price_shock_label":"switch"},{"agent_id":"y","price_shock_label":"stop"},{"agent_id":"z","price_shock_label":"keep"}])
    score=score_predictions(predictions,labels,reviewed_only=False)
    assert score["n"]==2 and score["accuracy"]==1
    assert score_predictions(predictions,labels,reviewed_only=True)["n"]==0
    labels=prepare_labels(labels)
    labels.loc[labels.agent_id=="y",["review_status","reviewed_label"]]=["verified","stop"]
    verified=score_predictions(predictions,labels,reviewed_only=True)
    assert verified["n"]==1 and verified["accuracy"]==1
    assert review_progress(labels)["verified"]==1


def test_zero_exposure_is_safe():
    predictions=run_simulation([sample_profile()],Scenario(target_brand="Red Bull"),RulesAgent())
    out=summarize_decisions(predictions)
    assert out["exposed"]==0 and out["switch_rate_exposed"]==0


def test_financial_arithmetic():
    m=FinanceAssumptions(10.0,2.0,1.0,10,-10).calculate()
    assert m["revenue_before_m"]==20
    assert m["revenue_after_m"]==pytest.approx(19.8)
    assert m["revenue_change_pct"]==pytest.approx(-1)


def test_unknown_event_is_rejected():
    with pytest.raises(ValueError):Scenario(event="stock_market_predict")
