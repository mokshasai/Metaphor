"""Concept studies must not disguise generated hypotheses as measured demand."""
import json
import pytest
from fastapi.testclient import TestClient
from server import app
from src.studies import StudyRequest, get_panel

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('CONSUMERSIM_DATA_DIR', str(tmp_path))
    monkeypatch.delenv('GOOGLE_API_KEY', raising=False)
    return TestClient(app)

def brief(**overrides):
    return dict(idea='A $2.49 electrolyte drink in campus shops', audience='College students who exercise', **overrides)

def reply(prompt):
    p=json.loads(prompt)
    return json.dumps({'takeaway':'The can is easier to try; the bundle reduces unit cost.', 'tradeoff':'Lower unit cost requires a larger upfront purchase.',
        'reactions':[{'persona_id':x['persona_id'],'option':o,'stance':'uncertain','appeal':'Campus pickup saves a shopping trip.','concern':'Upfront cost is a barrier.','question':'Which would you buy with your own money?'} for x in p['profiles'] for o in p['options']],
        'experiments':['Show both offers to five students; record A, B, or neither.']})

def test_offline_has_no_fake_sentiment(client):
    r=client.post('/api/studies',json=brief(alternative='A $7.99 four-pack of the same drink')).json()
    assert r['engine']=='research_plan' and r['reactions']==[]
    assert 'adopt_pct' not in json.dumps(r)
    assert r['panel_meta']['independent_respondents']==0
    assert '$2.49' in r['interview_plan'][1]['question']
    assert 'side by side' in r['interview_plan'][2]['question']
    assert client.get('/api/studies/'+r['study_id']).json()==r
    assert len(client.get('/api/studies').json()['studies'])==1

def test_ab_uses_same_six_profiles(client,monkeypatch):
    monkeypatch.setenv('GOOGLE_API_KEY','test-key')
    calls=[]
    def fake(key,model,system,prompt,**kwargs):
        calls.append(json.loads(prompt))
        return reply(prompt)
    monkeypatch.setattr('src.studies.generate',fake)
    r=client.post('/api/studies',json=brief(alternative='A $7.99 four-pack of the same drink')).json()
    assert r['engine']=='gemini' and len(r['reactions'])==12
    assert {x['persona_id'] for x in r['reactions'] if x['option']=='A'}=={x['persona_id'] for x in r['reactions'] if x['option']=='B'}
    assert len(calls)==1 and len(calls[0]['profiles'])==6
    assert 'test-key' not in json.dumps(r)

@pytest.mark.parametrize('mode',['outage','invented_id','duplicate','bad_stance'])
def test_failed_ai_never_produces_reactions(client,monkeypatch,mode):
    monkeypatch.setenv('GOOGLE_API_KEY','secret-key')
    def fake(*args,**kwargs):
        if mode=='outage': raise RuntimeError('secret-key provider text')
        r=json.loads(reply(args[3]))
        if mode=='invented_id': r['reactions'][0]['persona_id']='INVENTED'
        if mode=='duplicate': r['reactions'][0]=r['reactions'][1]
        if mode=='bad_stance': r['reactions'][0]['stance']='guaranteed buyer'
        return json.dumps(r)
    monkeypatch.setattr('src.studies.generate',fake)
    r=client.post('/api/studies',json=brief()).json()
    assert r['engine']=='research_plan' and r['reactions']==[]
    assert 'secret-key' not in json.dumps(r)

def test_validation_and_consent(client,monkeypatch):
    assert client.post('/api/studies',json=brief(alternative='A $2.49 electrolyte drink in campus shops')).status_code==422
    assert client.post('/api/studies',json={'idea':' '*15,'audience':' '*8}).status_code==422
    assert client.get('/api/studies/not-a-study').status_code==400
    assert client.post('/api/studies/panel',json=brief(source='company_data',version_id='missing')).status_code==400
    monkeypatch.setattr('src.studies.get_panel',lambda q: ([{'persona_id':'C1'}],{}))
    assert client.post('/api/studies',json=brief(source='company_data',consent=False)).status_code==400

def test_panel_is_stable_and_fictional():
    q=StudyRequest(**brief())
    assert get_panel(q)==get_panel(q)
    assert len(get_panel(q)[0])==6 and get_panel(q)[1]['independent_respondents']==0

def test_feedback_without_dataset(client):
    assert client.post('/api/feedback',json={'role':'Founder','clarity':4,'usefulness':3,'comment':'The comparison is clear.'}).status_code==200
    assert client.post('/api/feedback',json={'role':'Founder','clarity':0,'usefulness':5}).status_code==422
    assert client.post('/api/feedback',json={'study_id':'missing','role':'Founder','clarity':4,'usefulness':5}).status_code==400

def test_company_profiles_are_stable_and_restricted(monkeypatch):
    from types import SimpleNamespace
    profiles=[{'agent_id':str(i),'budget':'limited','brands':['Example'],
               'price_up_25pct_action':'PRIVATE_HOLDOUT','original_answer':'PRIVATE_RAW','timestamp':'PRIVATE_DATE'} for i in range(10)]
    monkeypatch.setattr('src.studies.list_versions',lambda:[{'version_id':'v1','original_filename':'survey.csv','independent_source_respondents':10}])
    monkeypatch.setattr('src.studies.load_version',lambda _:SimpleNamespace(profiles=profiles,count=10))
    q=StudyRequest(**brief(source='company_data',version_id='v1'))
    panel,meta=get_panel(q)
    assert len(panel)==6 and get_panel(q)[0]==panel
    assert meta['independent_respondents']==10
    serialized=json.dumps(panel)
    assert 'PRIVATE_' not in serialized and 'price_up_25pct_action' not in serialized


def test_plan_only_never_calls_external_provider(client,monkeypatch):
    monkeypatch.setenv('GOOGLE_API_KEY','configured-key')
    def unexpected(*args,**kwargs):
        pytest.fail('Plan-only mode must not call the external provider')
    monkeypatch.setattr('src.studies.generate',unexpected)
    r=client.post('/api/studies',json=brief(use_ai=False)).json()
    assert r['engine']=='research_plan' and r['ai_status']=='AI was not requested.'
