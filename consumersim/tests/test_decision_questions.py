from src.decision_questions import next_customer_tests
from src.investor_workflow import MarketShock

def test_action_prompts_are_business_focused():
    r=next_customer_tests(MarketShock(target_brand='Monster'),{}, {})
    assert len(r)==5
    assert 'real' in r[0]['question']
    assert 'business' in r[3]['prepare'] or 'unit' in r[3]['prepare']
