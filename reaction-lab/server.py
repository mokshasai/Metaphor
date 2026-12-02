from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json, re, webbrowser, threading, math, os
import yfinance as yf
ROOT=Path(__file__).resolve().parent
PORT=int(os.environ.get('PORT','8775'))
PUBLIC_HOST=os.environ.get('RENDER_EXTERNAL_HOSTNAME','')
ALLOWED_HOSTS={f'127.0.0.1:{PORT}',f'localhost:{PORT}', 'localhost', '127.0.0.1'}
if PUBLIC_HOST: ALLOWED_HOSTS.add(PUBLIC_HOST)
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def reply(self, status, data, kind='application/json'):
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
    def error_json(self,status,msg): self.reply(status,json.dumps({'error':msg}).encode())
    def do_GET(self):
        if self.headers.get('Host') not in ALLOWED_HOSTS:
            return self.error_json(403,'Invalid host')
        p=urlsplit(self.path)
        if p.path=='/': return self.reply(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        if p.path not in ('/api/quote','/api/history'): return self.error_json(404,'Not found')
        if self.headers.get('Sec-Fetch-Site') not in (None,'same-origin','none'): return self.error_json(403,'Cross-origin request denied')
        symbol=parse_qs(p.query).get('symbol',[''])[0]; key=self.headers.get('X-Finnhub-Token','').strip()
        if not re.fullmatch(r'[A-Z0-9.\-]{1,15}',symbol)  : return self.error_json(400,'Invalid symbol')
        if p.path=='/api/history':
            params=parse_qs(p.query); start=params.get('start',[''])[0]; end=params.get('end',[''])[0]
            from datetime import date
            try:
                a,b=date.fromisoformat(start),date.fromisoformat(end)
                if not 0<(b-a).days<=1900: raise ValueError()
            except ValueError: return self.error_json(400,'Invalid date range')
            try:
                hist=yf.Ticker(symbol).history(start=start,end=end,interval='1d',auto_adjust=False,timeout=20)
                rows=[dict(date=i.date().isoformat(),close=float(r['Close']),adjusted=float(r['Adj Close'])) for i,r in hist.iterrows() if math.isfinite(float(r['Close'])) and math.isfinite(float(r['Adj Close'])) and r['Close']>0 and r['Adj Close']>0]
                if not rows: return self.error_json(502,'No historical prices returned')
                return self.reply(200,json.dumps(dict(symbol=symbol,source='Yahoo Finance',rows=rows)).encode())
            except Exception: return self.error_json(502,'Yahoo history unavailable; retry later')
        if not key:
            try:
                hist=yf.Ticker(symbol).history(period='10d', interval='1d', auto_adjust=False, timeout=15)
                closes=hist['Close'].dropna()
                if len(closes)<2: return self.error_json(502,'Yahoo: insufficient closing prices')
                c,pc=map(float,closes.iloc[-2:][::-1]); t=int(closes.index[-1].timestamp())
                if not all(math.isfinite(x) and x>0 for x in (c,pc)): return self.error_json(502,'Yahoo: invalid prices')
                return self.reply(200,json.dumps(dict(c=c,pc=pc,d=c-pc,dp=100*(c/pc-1),t=t,source='Yahoo Finance',trading_date=closes.index[-1].date().isoformat())).encode())
            except Exception:
                return self.error_json(502,'Yahoo data unavailable; retry later or use optional Finnhub key')
        try:
            url='https://finnhub.io/api/v1/quote?'+urlencode({'symbol':symbol,'token':key})
            with urlopen(Request(url,headers={'Accept':'application/json'}),timeout=14) as r:
                data=json.loads(r.read()); self.reply(200,json.dumps(data).encode())
        except HTTPError as e: self.error_json(e.code,'Finnhub returned HTTP '+str(e.code))
        except (URLError,TimeoutError,ValueError,OSError): self.error_json(502,'Unable to retrieve Finnhub quote')
if __name__=='__main__':
    server=ThreadingHTTPServer(('0.0.0.0' if PUBLIC_HOST else '127.0.0.1',PORT),Handler)
    print(f'Reaction Lab listening on port {PORT}',flush=True)
    if not PUBLIC_HOST: threading.Timer(0.5,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}')).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
