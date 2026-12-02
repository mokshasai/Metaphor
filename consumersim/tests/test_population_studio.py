"""Source lineage, flexible imports, full population coverage and failure contracts."""
import io
import json
import pytest
from fastapi.testclient import TestClient
from server import app, _demo_requests
from src.population_studio import inspect_upload, example_responses

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('CONSUMERSIM_PUBLIC_DEMO','1')
    monkeypatch.setenv('CONSUMERSIM_DATA_DIR',str(tmp_path))
    monkeypatch.setenv('GOOGLE_API_KEY','test-key-not-real')
    _demo_requests.clear()
    yield TestClient(app)
    _demo_requests.clear()

def fake_model(key,model,system,prompt,**kwargs):
    q=json.loads(prompt)
    if 'assignments' in q:
        return json.dumps({'personas':[{'persona_id':x['persona_id'],'source_id':x['source_id'],'title':'A source-grounded test persona','summary':'Values the preferences in the provided source response.','decision_drivers':['Reported budget'],'assumptions':['May prefer a low-cost trial'],'unknowns':['Actual purchase decision']} for x in q['assignments']]})
    if 'personas' in q:
        return json.dumps({'responses':[{'persona_id':p['persona_id'],'choice':'A' if int(p['persona_id'][1:])%2 else ('B' if q['scenario']['offer_b'] else 'current'),'reason':'The stated offer may fit this supplied budget preference.','main_objection':'Upfront price needs checking.','would_change_mind':'Try the actual offer and compare total cost.','evidence_fields':list(p['source_facts'])[:1]} for p in q['personas']]})
    return json.dumps({'takeaway':'The test fixture splits choices across the supplied offers.','tradeoff':'Upfront commitment may outweigh the lower per-unit cost.','objections':['Total price needs testing with real buyers.'],'experiments':['Show both offers to real buyers; record their choice.'],'counts':{'A':99999}})

def request(**overrides):
    return {'audience':'College students buying drinks','source':'responses','rows':example_responses()['rows'],'total':100,'offset':0,'count':10,'consent':True,**overrides}

def test_flexible_csv_scrubs_contacts():
    d=inspect_upload(b'Name,Email,Budget,Free text\nMoksh,private@example.com,limited,Ask at test@example.com\nA,other@example.com,moderate,Convenient\n','survey.csv')
    assert d['original_rows']==2 and set(d['excluded_columns'])=={'Name','Email'}
    assert 'private@example.com' not in json.dumps(d) and 'test@example.com' not in json.dumps(d)
    assert 'Budget' in d['columns']

def test_json_provenance_and_xlsx():
    j=inspect_upload(json.dumps({'metadata':{'source_respondents':2},'agents':[{'is_synthetic':True,'budget':'limited'}]}).encode(),'agents.json')
    assert j['synthetic'] and j['declared_source_respondents']==2
    import pandas as pd
    f=io.BytesIO();pd.DataFrame([{'Budget':'limited','Need':'Convenience'}]).to_excel(f,index=False)
    assert inspect_upload(f.getvalue(),'survey.xlsx')['rows'][0]['answers']['Need']=='Convenience'

@pytest.mark.parametrize('raw,name',[(b'','a.csv'),(b'{}','a.json'),(b'abc','a.txt'),(b'Email\na@example.com\n','a.csv')])
def test_bad_imports(raw,name):
    with pytest.raises(ValueError):inspect_upload(raw,name)

def test_public_upload_is_stateless(client,tmp_path,monkeypatch):
    monkeypatch.setenv('CONSUMERSIM_DATA_DIR',str(tmp_path))
    r=client.post('/api/populations/inspect',files={'file':('survey.csv',b'Preference,Budget\nLow sugar,2 dollars\n','text/csv')})
    assert r.status_code==200 and r.json()['original_rows']==1 and not list(tmp_path.iterdir())
    assert client.post('/api/versions',files={'file':('survey.csv',b'x','text/csv')}).status_code==403

def test_full_100_generation_and_simulation(client,monkeypatch):
    monkeypatch.setattr('src.population_studio.generate',fake_model)
    people=[];decisions=[]
    for offset in range(0,100,10):
        r=client.post('/api/populations/generate',json=request(offset=offset));assert r.status_code==200,r.text
        people.extend(r.json()['personas'])
    assert len(people)==100 and len({p['persona_id'] for p in people})==100 and len({p['source_id'] for p in people})==36
    sources={r['source_id']:r['answers'] for r in example_responses()['rows']}
    assert all(p['source_facts']==sources[p['source_id']] for p in people)
    scenario={'offer_a':'A $2.49 single electrolyte drink','offer_b':'The same drink in a $7.99 four-pack'}
    for i in range(0,100,10):
        r=client.post('/api/populations/simulate',json={'audience':'College students buying drinks','scenario':scenario,'personas':people[i:i+10],'consent':True});assert r.status_code==200,r.text
        decisions.extend(r.json()['responses'])
    r=client.post('/api/populations/summarize',json={'audience':'College students buying drinks','scenario':scenario,'responses':decisions});assert r.status_code==200,r.text
    summary=r.json();assert summary['total_simulated']==100 and summary['counts']['A']==50 and summary['counts']['B']==50
    assert sum(summary['counts'].values())==100 and 'test-key-not-real' not in json.dumps(summary)

def test_permissions_and_batch_limits(client):
    assert client.post('/api/populations/generate',json=request(consent=False)).status_code==422
    assert client.post('/api/populations/generate',json=request(rows=[])).status_code==422
    assert client.post('/api/populations/generate',json=request(offset=95)).status_code==422

def test_missing_provider_has_no_fallback(client,monkeypatch):
    monkeypatch.delenv('GOOGLE_API_KEY',raising=False)
    r=client.post('/api/populations/generate',json=request())
    assert r.status_code==503 and 'personas' not in r.json()

@pytest.mark.parametrize('problem',['duplicate','wrong_source','invented_fact'])
def test_invalid_generation(client,monkeypatch,problem):
    def fake(*a,**kw):
        d=json.loads(fake_model(*a,**kw))
        if problem=='duplicate':d['personas'][1]=d['personas'][0]
        elif problem=='wrong_source':d['personas'][0]['source_id']='MADE_UP'
        else:d['personas'][0]['source_facts']={'made up':'value'}
        return json.dumps(d)
    monkeypatch.setattr('src.population_studio.generate',fake)
    assert client.post('/api/populations/generate',json=request()).status_code==502

def test_nonexistent_option_and_source_references(client,monkeypatch):
    monkeypatch.setattr('src.population_studio.generate',fake_model)
    people=client.post('/api/populations/generate',json=request()).json()['personas']
    q={'audience':'College students buying drinks','scenario':{'offer_a':'A $2.49 single electrolyte drink'},'personas':people,'consent':True}
    def bad_choice(*a,**kw):
        d=json.loads(fake_model(*a,**kw));d['responses'][0]['choice']='B';return json.dumps(d)
    monkeypatch.setattr('src.population_studio.generate',bad_choice)
    assert client.post('/api/populations/simulate',json=q).status_code==502
    def bad_reference(*a,**kw):
        d=json.loads(fake_model(*a,**kw));d['responses'][0]['evidence_fields']=['INVENTED_FIELD'];return json.dumps(d)
    monkeypatch.setattr('src.population_studio.generate',bad_reference)
    assert client.post('/api/populations/simulate',json=q).status_code==502

def test_demo_explicitly_fictional(client):
    d=client.get('/api/populations/example').json()
    assert d['synthetic'] and d['declared_source_respondents']==0 and len(d['rows'])==36

def test_retired_model_discovers_supported_fallback(client,monkeypatch):
    from src.google_ai import ProviderError
    calls=[]
    def model(key,name,system,prompt,**kw):
        calls.append(name)
        if len(calls)==1:raise ProviderError(404)
        return fake_model(key,name,system,prompt,**kw)
    monkeypatch.setattr('src.population_studio.generate',model)
    monkeypatch.setattr('src.population_studio.available_text_models',lambda key:('test-supported-flash',))
    r=client.post('/api/populations/generate',json=request())
    assert r.status_code==200 and r.json()['model']=='test-supported-flash' and len(calls)==2

def test_quota_failure_does_not_invent_a_population(client,monkeypatch):
    from src.google_ai import ProviderError
    def model(*a,**kw):raise ProviderError(429)
    monkeypatch.setattr('src.population_studio.generate',model)
    r=client.post('/api/populations/generate',json=request())
    assert r.status_code==429 and 'quota' in r.json()['detail'].lower() and 'personas' not in r.json()

def test_exact_unit_prices_keep_transaction_and_unit_budget_separate():
    from src.population_studio import Scenario,price_context
    s=Scenario(offer_a='A $2.49 single drink can',offer_b='The same drink in a $7.99 four-pack',price_a=2.49,price_b=7.99,units_b=4,currency='USD')
    prices=price_context(s)
    assert prices['A']['price_per_unit']==2.49
    assert prices['B']['price_per_unit']==1.9975 and prices['B']['transaction_total']==7.99
    assert price_context(Scenario(offer_a='A free product trial at the store',price_a=0))['A']['price_per_unit']==0
    with pytest.raises(ValueError):Scenario(offer_a='A single drink can at the store',units_a=0)

def test_provider_daily_quota_and_delay_are_safe():
    from urllib.error import HTTPError
    from src.google_ai import _safe_http_error
    payload={'error':{'message':'DO_NOT_EXPOSE_SECRET','details':[{'retryDelay':'45.5s'},{'violations':[{'quotaId':'GenerateRequestsPerDayPerProject'}]}]}}
    error=HTTPError('https://example.invalid',429,'Too many requests',{},io.BytesIO(json.dumps(payload).encode()))
    safe=_safe_http_error(error)
    assert safe.quota_kind=='daily' and safe.retry_after==47
    assert 'DO_NOT_EXPOSE_SECRET' not in str(safe)

def test_no_survey_mode_generates_only_synthetic_lineage(client,monkeypatch):
    monkeypatch.setattr('src.population_studio.generate',fake_model)
    r=client.post('/api/populations/generate',json=request(source='synthetic',rows=[]))
    assert r.status_code==200
    assert r.json()['source_rows_used_in_batch']==0
    assert all(p['source_id']=='SYNTHETIC' and p['source_facts']=={} for p in r.json()['personas'])
