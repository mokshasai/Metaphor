"""Metaphor workspace routing and unchanged market-data response contracts."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from platform_server import app

client=TestClient(app)

def test_home_links_both_hosted_workspaces():
    response=client.get('/')
    assert response.status_code==200
    assert 'href="/consumersim/"' in response.text
    assert 'href="/reaction-lab/"' in response.text
    assert '127.0.0.1' not in response.text
    assert client.get('/api/config').json()['products']['consumersim']['url']=='/consumersim/'
    assert client.get('/api/config').json()['products']['reaction_lab']['url']=='/reaction-lab/'

def test_reaction_workspace_and_return_links():
    response=client.get('/reaction-lab/')
    assert response.status_code==200
    assert 'Reaction Lab' in response.text
    assert '<a href="/">← Metaphor</a>' in response.text
    assert '<a href="/consumersim/">ConsumerSim ↗</a>' in response.text
    assert '/assets/reaction-readable.css' in response.text
    assert client.get('/reaction-lab',follow_redirects=False).status_code==307

def test_quote_preserves_provider_price_contract(monkeypatch):
    frame=pd.DataFrame({'Close':[100.0,105.0]},index=pd.to_datetime(['2026-11-27','2026-11-30']))
    monkeypatch.setitem(sys.modules,'yfinance',SimpleNamespace(Ticker=lambda _:SimpleNamespace(history=lambda **kw:frame)))
    response=client.get('/api/quote?symbol=TEST')
    assert response.status_code==200
    assert response.json()['c']==105 and response.json()['pc']==100 and response.json()['dp']==pytest.approx(5)
    assert response.headers['cache-control']=='no-store'

def test_history_preserves_adjusted_and_unadjusted_prices(monkeypatch):
    frame=pd.DataFrame({'Close':[100.0,105.0],'Adj Close':[99.0,104.0]},index=pd.to_datetime(['2026-11-27','2026-11-30']))
    monkeypatch.setitem(sys.modules,'yfinance',SimpleNamespace(Ticker=lambda _:SimpleNamespace(history=lambda **kw:frame)))
    response=client.get('/api/history?symbol=TEST&start=2026-11-01&end=2026-12-01')
    assert response.status_code==200
    assert response.json()['rows'][0]=={'date':'2026-11-27','close':100.0,'adjusted':99.0}

def test_market_provider_failure_is_explicit(monkeypatch):
    def failure(**kwargs):raise RuntimeError('PRIVATE_PROVIDER_DETAIL')
    monkeypatch.setitem(sys.modules,'yfinance',SimpleNamespace(Ticker=lambda _:SimpleNamespace(history=failure)))
    response=client.get('/api/quote?symbol=TEST')
    assert response.status_code==502 and 'PRIVATE_PROVIDER_DETAIL' not in response.text

def test_invalid_market_queries_never_reach_provider():
    assert client.get('/api/quote?symbol=../../secret').status_code==400
    assert client.get('/api/history?symbol=TEST&start=wrong&end=2026-12-01').status_code==400
    assert client.get('/api/history?symbol=TEST&start=2026-12-01&end=2026-11-01').status_code==400
