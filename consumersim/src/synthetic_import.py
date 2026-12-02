"""Versioned import of teammate-generated synthetic-agent JSON.

THIS DOES NOT transform 1000 bootstrap rows into 1000 independent humans.
The imported 25%-shock response is never stored inside model-facing profiles.
Prices in UNKNOWN/DOLLAR_UNSPECIFIED/INR are NOT treated as USD.
"""
from __future__ import annotations

import csv
import hashlib
import json
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

from .dataset_versions import versions_dir, MAX_IMPORT_BYTES
from .personas import write_personas


def import_synthetic_json(raw: bytes, filename: str, root: str | Path | None = None) -> dict:
    if not raw or len(raw) > MAX_IMPORT_BYTES:
        raise ValueError('JSON upload must be non-empty and less than 20 MB')
    try:
        doc = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('The selected file is not valid UTF-8 JSON') from exc
    if not isinstance(doc, dict) or not isinstance(doc.get('agents'), list) or not doc['agents']:
        raise ValueError('Expected an object containing a nonempty agents array')
    agents = doc['agents']
    if len(agents) > 10000:
        raise ValueError('Limit is 10,000 synthetic agent rows')
    info = doc.get('metadata') or {}
    nsource = info.get('source_respondents')
    if nsource is not None and (not isinstance(nsource, int) or nsource <= 0):
        raise ValueError('Invalid source_respondents field')
    profiles = []
    restricted = []
    seen = set()
    templates = set()
    for i, a in enumerate(agents):
        if not isinstance(a, dict) or not a.get('is_synthetic'):
            raise ValueError(f'Agent {i + 1} must be an explicitly marked synthetic-agent object')
        aid = str(a.get('agent_id') or f'SYN{i+1:05d}')[:60]
        template = str(a.get('template_id') or '')[:60]
        if aid in seen:
            raise ValueError('Duplicate agent IDs in uploaded JSON')
        seen.add(aid)
        if template:
            templates.add(template)
        curr = str(a.get('currency') or 'UNKNOWN')
        # Foreign and ambiguous currency MUST NOT silently become USD.
        usd = curr == 'USD'
        brands = a.get('brands_purchased') or []
        brands = [str(x)[:70] for x in brands[:12]] if isinstance(brands, list) else []
        contexts = a.get('contexts') or []
        motives = a.get('motives') or []
        def num(v):
            try:
                x = float(v)
                return x if 0 <= x <= 1000 else None
            except (TypeError, ValueError):
                return None
        profile = {
            'agent_id': aid, 'source_template_id': template, 'is_synthetic': True,
            'budget': str(a.get('budget') or '')[:90],
            'drinks_per_week': num(a.get('weekly_rate')) if a.get('simulation_eligibility') == 'active' else None,
            'sugar_preference': str(a.get('sugar_preference') or '')[:80],
            'brands': ', '.join(brands),
            'motivation': ', '.join(str(x)[:60] for x in motives[:10]) if isinstance(motives, list) else '',
            'activities': ', '.join(str(x)[:60] for x in contexts[:10]) if isinstance(contexts, list) else '',
            'typical_price_usd_per_serving': num(a.get('usual_price_per_drink')) if usd else None,
            'max_price_usd_per_serving': num(a.get('max_price_per_drink')) if usd else None,
            'unavailable_alternative': '', 'purchase_location': '',
            'discount_behavior': '',
            'source_currency': curr,
            'source_frequency_basis': str(a.get('weekly_rate_basis') or ''),
        }
        profiles.append(profile)
        restricted.append({'agent_id': aid, 'template_id': template, 'price_up_25pct_action': str(a.get('price_up_25pct_action') or '')[:90]})
    if nsource is None:
        nsource = len(templates)
    if nsource > len(templates):
        raise ValueError('Metadata source respondent count exceeds the number of template IDs')
    v = 'v' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + secrets.token_hex(5)
    parent = versions_dir(root)
    stage = parent / ('.staging_' + v)
    final = parent / v
    stage.mkdir(mode=0o700)
    try:
        (stage / 'source.json').write_bytes(raw)
        processed = stage / 'processed'
        processed.mkdir()
        with (processed / 'agent_profiles.jsonl').open('w', encoding='utf-8') as f:
            for p in profiles:
                f.write(json.dumps(p, ensure_ascii=False) + '\n')
        write_personas(profiles, processed / 'personas.jsonl')
        # Held-out answers remain separate; DO NOT use this field in model prompts.
        with (processed / 'source_labels_RESTRICTED.csv').open('w', newline='', encoding='utf-8') as f:
            wr = csv.DictWriter(f, fieldnames=['agent_id', 'template_id', 'price_up_25pct_action'])
            wr.writeheader()
            wr.writerows(restricted)
        meta = {
            'version_id': v, 'created_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'original_filename': Path(filename).name[:120], 'file_type': 'json', 'source': 'synthetic_agents_upload',
            'source_sha256': hashlib.sha256(raw).hexdigest(), 'response_count': len(profiles),
            'independent_source_respondents': nsource, 'synthetic': True,
            'manual_review_rows': None,
            'storage_format': 1,
            'warning': 'Bootstrap replicas are not independent respondents. USD-unit analysis excludes ambiguous/foreign-currency prices and imputed frequency rows by default.',
        }
        (stage / 'manifest.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
        stage.rename(final)
        return meta
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise
