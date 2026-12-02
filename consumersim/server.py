"""ConsumerSim Web Studio: a single-user FastAPI wrapper around the existing research engine.

- Does not ship with survey records.
- Versions each new import under CONSUMERSIM_DATA_DIR/versions.
- Local-first; do NOT expose on a public host with private customer data without auth,
  secure tenant isolation, and a privacy review.
"""
from __future__ import annotations

import json
import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.dataset_versions import import_bytes, list_versions, load_version, data_dir
from src.investor_workflow import (
    MarketShock, PANEL_NAMES, panel_summary, run_stress_test, monthly_signals,
    outcome_by_panel, company_sensitivity,
)
from src.personas import personas_from_profiles
from src.ai_concept import interview_many
from src.pilot_feedback import save_feedback
from src.playground import run_playground_simulation

ROOT = Path(__file__).resolve().parent
WEB = ROOT / 'web'


def _load_dotenv() -> None:
    """Load key=value pairs from local .env into os.environ if not already set."""
    env_file = ROOT / '.env'
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()
app = FastAPI(title='ConsumerSim Web Studio', version='1.0.0', docs_url='/api/docs')

class RunRequest(BaseModel):
    version_id: str
    brand: str = Field('Monster', min_length=1, max_length=45)
    target_price_pct: float = Field(18, ge=-80, le=150)
    rival_price_pct: float = Field(12, ge=-80, le=150)
    discretionary_squeeze_pct: float = Field(15, ge=-80, le=150)
    commodity_cost_pct: float = Field(10, ge=-80, le=150)
    months: int = Field(6, ge=1, le=12)
    reference_price: float = Field(3, ge=0.1, le=30)
    reduced_quantity_factor: float = Field(.7, ge=0, le=1)
    target_category_share: float = Field(.6, ge=0, le=1)
    baseline_monthly_units_m: float = Field(10, ge=0, le=100000)
    net_revenue_per_unit: float = Field(3, ge=0, le=1000)
    baseline_variable_cost_per_unit: float = Field(1.4, ge=0, le=1000)

class AIRequest(BaseModel):
    version_id: str
    idea: str = Field(..., min_length=4, max_length=500)
    consent: bool = False
    model: str = Field('gemini-2.5-flash', max_length=64)
    api_key: str = Field('', max_length=300)
    sample_count: int = Field(2, ge=1, le=3)

class FeedbackRequest(BaseModel):
    version_id: str
    role: str = Field(..., min_length=2, max_length=80)
    clarity: int = Field(..., ge=1, le=5)
    usefulness: int = Field(..., ge=1, le=5)
    comment: str = Field('', max_length=500)

class PlaygroundRequest(BaseModel):
    idea: str = Field(..., min_length=4, max_length=800)
    source: str = Field('synthetic', pattern='^(synthetic|socsci210|company_data)$')
    panel_size: int = Field(500, ge=5, le=1000)
    target_audience: str = Field('', max_length=200)
    version_id: str = Field('', max_length=80)
    model: str = Field('gemini-3.8-flash', max_length=64)


def _jsonify(item: Any) -> Any:
    """Convert pandas scalars and non-finite floats to strict JSON types."""
    import math
    import numpy as np
    if isinstance(item, (np.integer,)):
        return int(item)
    if isinstance(item, (np.floating, float)):
        v = float(item)
        return v if math.isfinite(v) else None
    if isinstance(item, dict):
        return {str(k): _jsonify(v) for k, v in item.items()}
    if isinstance(item, (list, tuple)):
        return [_jsonify(v) for v in item]
    return item


def _version(version_id: str):
    available = {v['version_id']: v for v in list_versions()}
    if version_id not in available:
        raise HTTPException(404, 'Dataset version not found')
    return load_version(version_id), available[version_id]


@app.get('/api/health')
def health():
    return {'ok': True, 'app': 'ConsumerSim', 'data_included_in_build': False}


@app.get('/api/versions')
def versions():
    return {'versions': list_versions()}


@app.post('/api/versions')
async def upload_version(file: UploadFile = File(...)):
    # File bytes are stored locally, not sent to any model provider.
    try:
        chunks = []
        total = 0
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > 20 * 1024 * 1024:
                raise HTTPException(413, 'Maximum upload size is 20 MB')
            chunks.append(chunk)
        raw = b''.join(chunks)
        if (file.filename or '').lower().endswith('.json'):
            from src.synthetic_import import import_synthetic_json
            metadata = import_synthetic_json(raw, file.filename or 'agents.json')
        else:
            metadata = import_bytes(raw, file.filename or 'upload.csv', source='web_upload')
        return metadata
    except HTTPException:
        raise
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(400, f'Could not process file ({type(exc).__name__}); check the file format and expected columns.') from exc
    finally:
        await file.close()


@app.get('/api/versions/{version_id}')
def get_version(version_id: str):
    bundle, meta = _version(version_id)
    # Persona descriptions may contain respondents' preferences; local-only app.
    personas = personas_from_profiles(bundle.profiles)
    return {
        'metadata': meta, 'count': bundle.count,
        'segments': [
            {'name': s, 'count': sum(s in p['segments'] for p in personas)}
            for s in sorted({seg for p in personas for seg in p['segments']})
        ],
        'sample_personas': [
            {'agent_id': p['agent_id'], 'title': p['persona_title'],
             'summary': p['summary'], 'segments': p['segments'],
             'unknowns': p['unknowns']}
            for p in personas[:5]
        ],
        'qa': {k: v for k, v in bundle.qa.items() if k in ('response_count', 'manual_review_rows', 'price_shock_labels')},
    }


@app.post('/api/run')
def run_scenario(q: RunRequest):
    bundle, meta = _version(q.version_id)
    shock = MarketShock(
        target_brand=q.brand, target_price_pct=q.target_price_pct,
        rival_price_pct=q.rival_price_pct,
        discretionary_squeeze_pct=q.discretionary_squeeze_pct,
        commodity_cost_pct=q.commodity_cost_pct, months=q.months,
        reference_price=q.reference_price,
        reduced_quantity_factor=q.reduced_quantity_factor,
        target_category_share=q.target_category_share,
    )
    decisions = run_stress_test(bundle.profiles, shock)
    monthlies = monthly_signals(decisions)
    economics = company_sensitivity(
        monthlies, shock,
        baseline_monthly_units_m=q.baseline_monthly_units_m,
        net_revenue_per_unit=q.net_revenue_per_unit,
        baseline_variable_cost_per_unit=q.baseline_variable_cost_per_unit,
    )
    last_month = q.months
    panel_table = panel_summary(bundle.profiles, q.brand).to_dict('records')
    responses = outcome_by_panel(decisions, last_month).to_dict('records')
    final = decisions[decisions['month'] == last_month]
    # Save an audit snapshot WITHOUT the original private survey answers. Dataset version is referenced.
    result = _jsonify({
        'run_id': datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ_') + secrets.token_hex(4),
        'dataset_id': q.version_id,
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'assumptions': q.model_dump(),
        'population': {'profiles': bundle.count, 'source': meta['original_filename'],
                       'independent_source_respondents': meta.get('independent_source_respondents', bundle.count),
                       'synthetic': bool(meta.get('synthetic', False))},
        'panels': panel_table,
        'outcomes': responses,
        'monthly': monthlies.to_dict('records'),
        'finance': economics.to_dict('records'),
        'examples': final[['agent_id', 'panel', 'choice', 'reason', 'baseline_target_units', 'scenario_target_units']].head(16).to_dict('records'),
        'model': 'Explicit heuristic stress test; no empirically calibrated behavioral accuracy',
        'limitations': [
            'Scenario outputs are hypothesis-driven, not proven predictions of real purchases.',
            'A brand mention does not verify loyalty or measured market share.',
            'Financial results use hypothetical unit volumes, unit economics, and core-panel extrapolation.',
            'Unknown outcomes are excluded from estimated volume ratios and coverage is displayed.',
        ],
    })
    out = data_dir() / 'runs'
    out.mkdir(parents=True, exist_ok=True)
    (out / (result['run_id'] + '.json')).write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


RUN_RE = re.compile(r'^\d{8}T\d{6}Z_[a-f0-9]{8}$')

@app.get('/api/runs/{run_id}/brief')
def get_brief(run_id: str):
    if not RUN_RE.fullmatch(run_id):
        raise HTTPException(400, 'Invalid run ID')
    path = data_dir() / 'runs' / (run_id + '.json')
    if not path.exists():
        raise HTTPException(404, 'Run not found')
    o = json.loads(path.read_text(encoding='utf-8'))
    latest = o['monthly'][-1]
    fin = o['finance'][-1]
    def f(x, suffix=''):
        return ('Not estimated' if x is None else f'{x:.1f}{suffix}')
    md = f'''# ConsumerSim — Decision Research Brief

**Run:** {o['run_id']}  
**Dataset:** {o['dataset_id']}  
**Method:** Transparent heuristic stress test; not validated human-behavior prediction.

## Business decision

Should a business change the price of **{o['assumptions']['brand']}** by **{o['assumptions']['target_price_pct']:.0f}%**, given a **{o['assumptions']['discretionary_squeeze_pct']:.0f}%** discretionary-spending squeeze?

## Audience and coverage

- {o['population']['profiles']} profile records; independent original respondents: {o['population']['independent_source_respondents']}
- Covered eligible core panel: {f(latest['coverage_pct'], '%')}
- Estimated core-panel volume sensitivity in month {latest['month']}: {f(latest['volume_delta_pct'], '%')}

## Hypothetical business sensitivity

- Baseline revenue: {f(fin['revenue_before_m'])} million currency units/month
- Scenario revenue: {f(fin['revenue_after_m'])} million currency units/month
- Modeled revenue change: {f(fin['revenue_change_pct'], '%')}

## Questions to validate with real customers

1. Which consumers would actually switch brands versus buy fewer units at the new price?
2. Are substitutes cheaper after competitors also change prices?
3. Are the surveyed profiles representative of our desired target market?
4. Does a real price A/B test or transaction history support this volume response?

## Boundaries

'''
    md += '\n'.join('- ' + x for x in o['limitations']) + '\n'
    return PlainTextResponse(md, media_type='text/markdown', headers={'Content-Disposition': f'attachment; filename="ConsumerSim_{run_id}_brief.md"'})


@app.post('/api/ai')
def ai_concept(q: AIRequest):
    if not q.consent:
        raise HTTPException(400, 'Explicit consent is required before sending profile details to an AI provider')
    bundle, _ = _version(q.version_id)
    key = q.api_key or os.environ.get('GOOGLE_API_KEY', '')
    if not key:
        raise HTTPException(400, 'Supply a Google API key or configure GOOGLE_API_KEY')
    try:
        result = interview_many(bundle.profiles[:q.sample_count], q.idea, api_key=key, model=q.model)
        return {'reactions': result, 'method': 'Opt-in generative AI exploratory interview. No predictive accuracy claims.',
                'profile_fields_shared': ['agent_id', 'budget', 'drinks_per_week', 'sugar_preference', 'brands', 'motivation', 'activities', 'unavailable_alternative']}
    except Exception as exc:
        # Do not leak credentials or raw provider messages in user-facing errors.
        raise HTTPException(502, f'AI request failed ({type(exc).__name__}). Check your key, model, quota, and network.') from exc


@app.get('/api/playground/status')
def playground_status():
    return {
        'gemini_configured': bool(os.environ.get('GOOGLE_API_KEY', '').strip()),
        'default_model': 'gemini-3.8-flash',
        'sources': ['synthetic', 'socsci210', 'company_data'],
    }


@app.post('/api/playground/run')
def playground_run(q: PlaygroundRequest):
    key = os.environ.get('GOOGLE_API_KEY', '').strip()
    profiles = None
    if q.source == 'company_data':
        if not q.version_id:
            raise HTTPException(400, 'Select or upload a company dataset first to use company_data')
        bundle, _ = _version(q.version_id)
        profiles = bundle.profiles
    try:
        return run_playground_simulation(
            idea=q.idea,
            source=q.source,
            panel_size=q.panel_size,
            target_audience=q.target_audience,
            company_profiles=profiles,
            api_key=key,
            model=q.model,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f'Playground simulation failed ({type(exc).__name__}).') from exc


@app.post('/api/feedback')
def feedback(q: FeedbackRequest):
    _version(q.version_id)
    save_feedback(q.role, q.clarity, q.usefulness, q.comment, dataset_id=q.version_id)
    return {'saved': True}


@app.get('/')
def home():
    return FileResponse(WEB / 'index.html')

app.mount('/assets', StaticFiles(directory=WEB), name='assets')
