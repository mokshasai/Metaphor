from src.ai_concept import minimal_profile, interview_many
from src.pilot_feedback import save_feedback
import pytest

def test_minimal_profile_never_leaks_holdout():
    x=minimal_profile({"agent_id":"A","budget":"limited","motivation":"studying", "price_up_25pct_action":"switch", "original_answer":"secret","timestamp":"tomorrow"})
    assert x=={"agent_id":"A","budget":"limited","motivation":"studying"}

def test_concept_validation_requires_one_to_three():
    with pytest.raises(ValueError):
        interview_many([],"idea",api_key="fake")

def test_feedback_persists_locally(tmp_path,monkeypatch):
    monkeypatch.setattr('src.pilot_feedback.data_dir',lambda:tmp_path)
    p=save_feedback("Founder",4,5,"Simplify pricing",dataset_id="test")
    assert p.exists() and 'Simplify pricing' in p.read_text()

def test_ai_concept_structured_response_with_mock(monkeypatch):
    import json
    from src.ai_concept import interview_one
    calls=[]
    def fake_generate(api_key, model, system_instruction, prompt, **kwargs):
        calls.append({'api_key':api_key,'model':model,'system_instruction':system_instruction,'prompt':prompt,'kwargs':kwargs})
        return json.dumps({
            'reaction':'uncertain','concern':'Taste may be too sweet','validation_question':'Would you sample it?'
        })
    monkeypatch.setattr('src.ai_concept.generate', fake_generate)
    out=interview_one({'agent_id':'A1','budget':'limited','price_up_25pct_action':'switch'}, 'New citrus drink',api_key='fake')
    assert out['reaction']=='uncertain'
    message=calls[0]['prompt']
    assert 'price_up_25pct_action' not in message
    assert 'switch' not in message
