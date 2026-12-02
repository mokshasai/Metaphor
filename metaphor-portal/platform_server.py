"""Metaphor hosted portal and Reaction Lab adapter. ConsumerSim is routed separately."""
from __future__ import annotations

import json
import math
import os
import re
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from fastapi import FastAPI, Header, HTTPException, Request as WebRequest
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
app = FastAPI(title='Metaphor', docs_url=None, redoc_url=None)


@app.exception_handler(HTTPException)
async def compatible_market_error(request: WebRequest, exc: HTTPException):
    if request.url.path in {'/api/quote', '/api/history', '/reaction-lab/api/quote', '/reaction-lab/api/history'}:
        return JSONResponse({'error': exc.detail}, status_code=exc.status_code, headers={'Cache-Control': 'no-store'})
    return await http_exception_handler(request, exc)


@app.get('/')
def home():
    return FileResponse(ROOT / 'index.html')


@app.get('/api/config')
def config():
    return {'brand': 'Metaphor', 'products': {
        'consumersim': {'url': '/consumersim/'},
        'reaction_lab': {'url': '/reaction-lab/'},
    }}


@app.get('/api/health')
def health():
    return {'ok': True, 'platform': 'Metaphor', 'workspaces': ['ConsumerSim', 'Reaction Lab']}


@app.get('/reaction-lab')
def reaction_redirect():
    return RedirectResponse('/reaction-lab/', status_code=307)


@app.get('/reaction-lab/')
def reaction_home():
    source = ROOT / 'reaction-lab' / 'index.html'
    if not source.is_file():
        source = ROOT.parent / 'reaction-lab' / 'index.html'
    html = source.read_text(encoding='utf-8')
    html = html.replace('</head>', '<link rel="stylesheet" href="/assets/reaction-readable.css?v=1"></head>', 1)
    html = html.replace('<nav id="nav">', '<div class="metaphor-workspaces"><a href="/">← Metaphor</a><a href="/consumersim/">ConsumerSim ↗</a></div><nav id="nav">', 1)
    return HTMLResponse(html)


def valid_symbol(symbol):
    if not re.fullmatch(r'[A-Z0-9.\-]{1,15}', symbol):
        raise HTTPException(400, 'Invalid symbol')
    return symbol


@app.get('/api/quote')
@app.get('/reaction-lab/api/quote')
def quote(symbol: str = '', x_finnhub_token: str = Header(default='')):
    valid_symbol(symbol)
    if x_finnhub_token:
        url = 'https://finnhub.io/api/v1/quote?' + urlencode({'symbol': symbol, 'token': x_finnhub_token.strip()})
        try:
            with urlopen(Request(url, headers={'Accept': 'application/json'}), timeout=14) as response:
                data = json.loads(response.read())
            return JSONResponse(data, headers={'Cache-Control': 'no-store'})
        except (HTTPError, URLError, TimeoutError, ValueError, OSError):
            raise HTTPException(502, 'Unable to retrieve Finnhub quote') from None
    try:
        import yfinance as yf
        history = yf.Ticker(symbol).history(period='10d', interval='1d', auto_adjust=False, timeout=15)
        closes = history['Close'].dropna()
        if len(closes) < 2:
            raise ValueError()
        current, previous = float(closes.iloc[-1]), float(closes.iloc[-2])
        if not all(math.isfinite(x) and x > 0 for x in (current, previous)):
            raise ValueError()
        data = dict(c=current, pc=previous, d=current-previous, dp=100*(current/previous-1),
                    t=int(closes.index[-1].timestamp()), source='Yahoo Finance',
                    trading_date=closes.index[-1].date().isoformat())
        return JSONResponse(data, headers={'Cache-Control': 'no-store'})
    except Exception:
        raise HTTPException(502, 'Yahoo data unavailable; retry later or use the optional Finnhub key') from None


@app.get('/api/history')
@app.get('/reaction-lab/api/history')
def history(symbol: str = '', start: str = '', end: str = ''):
    valid_symbol(symbol)
    try:
        a, b = date.fromisoformat(start), date.fromisoformat(end)
        if not 0 < (b-a).days <= 1900:
            raise ValueError()
    except ValueError:
        raise HTTPException(400, 'Invalid date range') from None
    try:
        import yfinance as yf
        table = yf.Ticker(symbol).history(start=start, end=end, interval='1d', auto_adjust=False, timeout=20)
        rows = [dict(date=i.date().isoformat(), close=float(r['Close']), adjusted=float(r['Adj Close']))
                for i, r in table.iterrows() if math.isfinite(float(r['Close'])) and math.isfinite(float(r['Adj Close']))
                and r['Close'] > 0 and r['Adj Close'] > 0]
        if not rows:
            raise ValueError()
        return JSONResponse(dict(symbol=symbol, source='Yahoo Finance', rows=rows), headers={'Cache-Control': 'no-store'})
    except Exception:
        raise HTTPException(502, 'Yahoo history unavailable; retry later') from None


app.mount('/assets', StaticFiles(directory=ROOT / 'assets'), name='assets')
