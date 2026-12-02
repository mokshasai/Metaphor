"""Descriptive analytics derived from uploaded surveys or intentionally synthetic demo data."""
from __future__ import annotations
from collections import Counter
import pandas as pd
from .brands import brand_tags
from .constants import BUDGETS
from .agents import float_or_none


def coverage(profiles: list[dict]) -> dict:
    n=len(profiles)
    if not n:return {"count":0,"budget":0,"frequency":0,"typical_price":0,"max_price":0,"sugar":0}
    return {"count":n,
            "budget":sum(bool(p.get("budget")) for p in profiles),
            "frequency":sum(float_or_none(p.get("drinks_per_week")) is not None for p in profiles),
            "typical_price":sum(float_or_none(p.get("typical_price_usd_per_serving")) is not None for p in profiles),
            "max_price":sum(float_or_none(p.get("max_price_usd_per_serving")) is not None for p in profiles),
            "sugar":sum(bool(p.get("sugar_preference")) for p in profiles)}


def summary_stats(profiles: list[dict]) -> dict:
    n=len(profiles)
    if not n:return {}
    prices=[float_or_none(p.get("typical_price_usd_per_serving")) for p in profiles]
    prices=[p for p in prices if p is not None]
    freqs=[float_or_none(p.get("drinks_per_week")) for p in profiles]
    freqs=[x for x in freqs if x is not None]
    return {"n":n,"median_price":float(pd.Series(prices).median()) if prices else None,
            "median_weekly":float(pd.Series(freqs).median()) if freqs else None,
            "coverage":coverage(profiles)}


def budget_counts(profiles: list[dict]) -> pd.DataFrame:
    counts=Counter(p.get("budget") for p in profiles)
    names=BUDGETS+["Unclear / missing"]
    return pd.DataFrame({"budget":names,"count":[counts.get(x,0) for x in BUDGETS]+[sum(v for k,v in counts.items() if k not in BUDGETS)]})


def brand_counts(profiles: list[dict]) -> pd.DataFrame:
    c=Counter(brand for p in profiles for brand in brand_tags(p))
    return pd.DataFrame([{"brand":k,"mentions":v} for k,v in c.most_common(12)])


def feature_table(profiles: list[dict]) -> pd.DataFrame:
    cols=("agent_id","budget","drinks_per_week","sugar_preference","typical_price_usd_per_serving","max_price_usd_per_serving","brands")
    return pd.DataFrame([{c:p.get(c) for c in cols} for p in profiles])
