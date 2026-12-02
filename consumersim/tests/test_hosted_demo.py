"""Hosted visitor isolation and multiple realistic offer/failure scenarios."""
import json
import pytest
from fastapi.testclient import TestClient
from server import app, _demo_requests

SCENARIOS = [
    ('drink', 'A $2.49 zero-sugar electrolyte drink sold on campus', 'College students who exercise', 'The same drink sold in a $7.99 four-pack'),
    ('subscription', 'A $14.99/month workout app with AI meal suggestions', 'Current fitness app subscribers', 'A $9.99 workout plan with an optional $3 meal add-on'),
    ('meal', 'A $25 weekly ingredient bundle for five vegetarian dinners', 'Students cooking in shared kitchens', 'A $6 single vegetarian meal kit with no subscription'),
    ('single', 'A reusable $12 notebook with replaceable paper inserts', 'Students who take handwritten notes', ''),
    ('unicode', 'A ₹99 reusable lunch box reservation service on campus', 'Students seeking affordable vegetarian lunches', 'A ₹399 five-day lunch box reservation bundle'),
    ('markup', 'A <script>alert("test")</script> labeled mock offer', 'Security testing of plain text rendering', ''),
]

@pytest.fixture
def public_client(tmp_path,monkeypatch):
    monkeypatch.setenv('CONSUMERSIM_PUBLIC_DEMO','1')
    monkeypatch.setenv('CONSUMERSIM_DATA_DIR',str(tmp_path))
    monkeypatch.delenv('GOOGLE_API_KEY',raising=False)
    _demo_requests.clear()
    yield TestClient(app),tmp_path
    _demo_requests.clear()

@pytest.mark.parametrize('name,idea,audience,alternative',SCENARIOS)
def test_offers_return_specific_plans_without_fake_results(public_client,name,idea,audience,alternative):
    c,root=public_client
    r=c.post('/api/studies',json={'idea':idea,'audience':audience,'alternative':alternative})
    assert r.status_code==200
    d=r.json()
    assert d['brief']['idea']==idea and d['brief']['audience']==audience
    assert idea in d['interview_plan'][1]['question']
    assert len(d['panel'])==6 and len(d['interview_plan'])==4
    assert d['engine']=='research_plan' and d['reactions']==[]
    assert d['storage']=='browser' and not list(root.iterdir())
    assert 'no-store' in r.headers['cache-control']

@pytest.mark.parametrize('method,path',[
    ('post','/api/versions'),('post','/api/ai'),('post','/api/run'),
    ('post','/api/playground/run'),('post','/api/feedback'),
    ('get','/api/studies/20261201T000000Z_12345678'),
    ('get','/api/versions/v20261201T000000Z_1234567890'),
    ('get','/api/runs/20261201T000000Z_12345678/brief'),
])
def test_shared_data_routes_are_unavailable(public_client,method,path):
    c,_=public_client
    r=getattr(c,method)(path)
    assert r.status_code==403

def test_history_and_versions_do_not_leak_disk_records(public_client):
    c,root=public_client
    (root/'studies').mkdir()
    (root/'studies'/'private.json').write_text(json.dumps({'study_id':'private','brief':{'idea':'PRIVATE_SECRET'},'created_at':'today','engine':'gemini'}))
    assert c.get('/api/studies').json()=={'studies':[]}
    assert c.get('/api/versions').json()=={'versions':[]}
    assert c.get('/api/playground/status').json()['public_demo']
    assert c.get('/pricing',follow_redirects=False).status_code==307

def test_private_profile_source_rejected(public_client):
    c,_=public_client
    q={'idea':SCENARIOS[0][1],'audience':SCENARIOS[0][2],'source':'company_data','version_id':'anything','consent':True}
    assert c.post('/api/studies',json=q).status_code==400
    assert c.post('/api/studies/panel',json=q).status_code==400

def test_demo_throttle_returns_actionable_error(public_client):
    c,_=public_client
    q={'idea':SCENARIOS[0][1],'audience':SCENARIOS[0][2],'use_ai':False}
    for _ in range(8): assert c.post('/api/studies',json=q).status_code==200
    r=c.post('/api/studies',json=q)
    assert r.status_code==429 and r.headers['retry-after']=='600'

def test_oversized_blank_and_identical_offers(public_client):
    c,_=public_client
    idea=SCENARIOS[0][1]
    for q in [{'idea':'x'*1201,'audience':'College students'}, {'idea':' '*20,'audience':'College students'},
              {'idea':idea,'audience':'College students','alternative':idea.upper()}]:
        assert c.post('/api/studies',json=q).status_code==422
