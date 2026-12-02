"""Fair model integration and honest low-accuracy diagnostics."""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import pytest
from src.peer_models import normalize_predictions,read_predictions
from src.benchmarks import benchmark_model,benchmark_many,constant_baseline,eligible_labels
from src.team_adapter import TeamPythonAgent
from src.scenarios import Scenario
from src.simulation import run_simulation
from src.storage import load_bundle


def predictions():
    return pd.DataFrame({"Agent ID": ["a","b","c"],
                         "Predicted Label": ["switch brands","uncertain","keep"],
                         "Reason": ["Price", "Unknown", "Loyal"]})


def targets():
    return pd.DataFrame({"agent_id":["a","b","c"],
                         "price_shock_label":["switch","stop","switch"],
                         "review_status":["verified","verified","verified"],
                         "reviewed_label":["switch","stop","switch"]})


def test_peer_aliases_and_contract():
    pred=normalize_predictions(predictions(),"Friend A")
    assert list(pred.columns)==["agent_id","choice","reason","model_name"]
    assert pred.choice.tolist()==["switch","uncertain","keep"]
    assert pred.model_name.tolist()==["Friend A"]*3


def test_failed_unknown_labels_no_guessed_mapping():
    with pytest.raises(ValueError,match="Unknown choice"):
        normalize_predictions(pd.DataFrame({"agent_id":["a"],"choice":["yes"]}))
    with pytest.raises(ValueError,match="Duplicate predictions"):
        normalize_predictions(pd.DataFrame({"agent_id":["a","a"],"choice":["keep","switch"]}))
    with pytest.raises(ValueError,match="required columns"):
        normalize_predictions(pd.DataFrame({"prediction":["keep"]}))


def test_csv_jsonl_import_round_trip(tmp_path):
    csv_path=tmp_path/"team.csv"
    csv_path.write_text("agent_id,choice,reason\na,switch,price\nb,uncertain,no info\n",encoding="utf-8")
    assert read_predictions(csv_path,model_name="test").shape==(2,4)
    assert read_predictions(csv_path.read_bytes(),filename="predictions.csv").shape==(2,4)
    json_path=tmp_path/"model.jsonl"
    json_path.write_text('{"agent_id":"a","choice":"stop"}\n',encoding="utf-8")
    assert read_predictions(json_path).iloc[0].choice=="stop"
    with pytest.raises(ValueError):read_predictions(b"bad",filename="evil.pkl")


def test_coverage_penalizes_abstentions():
    result=benchmark_model(predictions(),targets(),verified_only=True)
    assert result["eligible"]==3
    assert result["responded"]==2
    assert result["correct"]==1
    assert result["coverage"]==pytest.approx(2/3)
    assert result["selective_accuracy"]==pytest.approx(.5)
    assert result["accuracy_all_eligible"]==pytest.approx(1/3)
    assert result["abstained_or_missing"]==1
    assert result["macro_f1_all_eligible"]<1


def test_no_evaluated_labels_no_accuracy():
    labels=targets();labels["review_status"]="unreviewed"
    result=benchmark_model(predictions(),labels,verified_only=True)
    assert result["eligible"]==0 and result["accuracy_all_eligible"] is None
    exploratory=benchmark_model(predictions(),labels,verified_only=False)
    assert exploratory["label_quality"].startswith("preliminary")
    assert exploratory["eligible"]==3


def test_multiple_models_share_denominator():
    a=normalize_predictions(predictions(),"A")
    b=constant_baseline(["a","b","c"],"keep")
    board,_=benchmark_many({"A":a,"B":b},targets(),verified_only=True)
    assert board.eligible.tolist()==[3,3]
    assert len(board)==2


def test_unknown_ids_reported_and_not_scored():
    pred=pd.DataFrame({"agent_id":["unknown"],"choice":["keep"]})
    r=benchmark_model(pred,targets())
    assert r["unknown_ids"]==1
    assert r["accuracy_all_eligible"]==0
    assert r["responded"]==0


def test_team_python_adapter_drops_unwanted_fields():
    agent=TeamPythonAgent("team_models.example_predictor:predict",name="test team")
    profile={"agent_id":"a","typical_price_usd_per_serving":3,
             "max_price_usd_per_serving":3.10, "budget":"limited"}
    result=agent.predict(profile,Scenario(percent=25))
    assert result.choice=="switch"
    assert result.method=="test team"
    with pytest.raises(ValueError,match="Holdout"):
        agent.predict({**profile,"price_shock_label":"switch"},Scenario())


def test_demo_end_to_end_against_preliminary_labels():
    from scripts.make_demo import main as make_demo
    # Keep tests data-free: generate temporary synthetic survey profiles on demand.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        make_demo(tmp, n=16)
        bundle=load_bundle(tmp, kind="synthetic")
    agent=TeamPythonAgent("team_models.example_predictor:predict")
    predicted=run_simulation(bundle.profiles[:10],Scenario(),agent)
    result=benchmark_model(predicted,bundle.labels,verified_only=False)
    assert result["eligible"]>0
    assert result["responded"]<=result["eligible"]
    assert result["label_quality"].startswith("preliminary")
