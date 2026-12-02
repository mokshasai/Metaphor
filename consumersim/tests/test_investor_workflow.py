"""Guardrails for the single-story investor stress-test system."""
from __future__ import annotations

import math
import pytest

from src.investor_workflow import (
    MarketShock, PANEL_NAMES, panel_for, panel_summary, run_stress_test,
    monthly_signals, company_sensitivity, analyst_questions,
)


def toy():
    return [
        {"agent_id":"A", "brands":"Monster", "budget":"limited", "drinks_per_week":7,
         "typical_price_usd_per_serving":3,"max_price_usd_per_serving":4,
         "unavailable_alternative":"I would buy Celsius"},
        {"agent_id":"B", "brands":"Monster", "budget":"comfortable", "drinks_per_week":3,
         "typical_price_usd_per_serving":3,"max_price_usd_per_serving":3.1,
         "unavailable_alternative":"No substitute"},
        {"agent_id":"C", "brands":"Red Bull", "budget":"limited", "drinks_per_week":2,
         "typical_price_usd_per_serving":3,"max_price_usd_per_serving":4},
        {"agent_id":"D", "brands":"Ghost", "budget":"comfortable", "drinks_per_week":2},
        {"agent_id":"E", "brands":"", "budget":"moderate"},
    ]


def test_panels_are_exclusive_exhaustive_and_grounded():
    names=[panel_for(p,"Monster") for p in toy()]
    assert names == [PANEL_NAMES[0],PANEL_NAMES[0],PANEL_NAMES[1],PANEL_NAMES[2],PANEL_NAMES[3]]
    summary=panel_summary(toy(),"Monster")
    assert sum(summary.survey_profiles)==len(toy())
    assert set(summary.panel)==set(PANEL_NAMES)


def test_zero_shock_no_change_when_price_within_ceiling():
    shock=MarketShock(target_brand="Monster",target_price_pct=0,
                      discretionary_squeeze_pct=0,months=3,target_category_share=1)
    result=run_stress_test(toy(),shock)
    assert len(result)==3*5
    assert result[(result.panel==PANEL_NAMES[0]) & (result.month==1)].choice.to_list()==["keep","keep"]
    signals=monthly_signals(result)
    assert all(abs(x) < 1e-10 for x in signals.volume_delta_pct)
    assert (signals.coverage_pct <= 100).all()


def test_price_shock_decisions_not_inferred_for_rivals():
    shock=MarketShock(target_brand="Monster",target_price_pct=30,months=6)
    result=run_stress_test(toy(),shock)
    rival=result[(result.agent_id=="D")]
    assert set(rival.choice)=={"outside_target"}
    assert rival.scenario_target_units.isna().all()
    core=result[(result.agent_id=="A")]
    assert core[core.month==1].iloc[0].choice=="keep"
    assert core[core.month==6].iloc[0].choice=="switch"


def test_allocation_weights_do_not_multiply_independent_profile_count():
    shock=MarketShock(target_brand="Monster",target_price_pct=5,months=2)
    sizes={PANEL_NAMES[0]:10000,PANEL_NAMES[1]:5000,PANEL_NAMES[2]:5000,PANEL_NAMES[3]:0}
    frame=run_stress_test(toy(),shock,sizes)
    assert len(frame)==10
    assert frame[(frame.month==1)&(frame.panel==PANEL_NAMES[0])].panel_weight.sum()==10000
    assert frame[(frame.month==1)&(frame.panel==PANEL_NAMES[3])].panel_weight.sum()==0


def test_missing_prices_stay_unknown_and_coverage_is_reported():
    entries=toy() + [{"agent_id":"F","brands":"Monster","budget":"limited","drinks_per_week":4,
                      "max_price_usd_per_serving":None}]
    frame=run_stress_test(entries,MarketShock(months=2))
    signals=monthly_signals(frame)
    assert (signals.coverage_pct<100).all()
    assert set(frame[frame.agent_id=="F"].choice)=={"uncertain"}


def test_company_math_is_isolated_and_disclosed():
    shock=MarketShock(target_price_pct=10,commodity_cost_pct=20,discretionary_squeeze_pct=0,months=2)
    monthly=monthly_signals(run_stress_test(toy(),shock))
    fin=company_sensitivity(monthly,shock,baseline_monthly_units_m=10,
                             net_revenue_per_unit=3,baseline_variable_cost_per_unit=1)
    assert fin.revenue_before_m.tolist()==[30,30]
    assert all(math.isfinite(x) for x in fin.revenue_after_m.dropna())
    qs=analyst_questions(shock,monthly.iloc[-1].to_dict(),fin.iloc[-1].to_dict())
    assert len(qs)>=4
    assert "assum" in " ".join(q["prepare"] for q in qs).lower()


def test_invalid_inputs_fail_closed():
    with pytest.raises(ValueError):MarketShock(months=0)
    with pytest.raises(ValueError):MarketShock(target_category_share=1.1)
    with pytest.raises(ValueError):run_stress_test(toy(),MarketShock(),{PANEL_NAMES[0]:-1})
    with pytest.raises(ValueError):run_stress_test([toy()[0],toy()[0]],MarketShock())
    with pytest.raises(ValueError):company_sensitivity(monthly_signals(run_stress_test(toy(),MarketShock())),MarketShock(),-3)


def test_rival_price_change_is_not_a_dead_control():
    shock=MarketShock(target_brand="Monster", target_price_pct=30, rival_price_pct=40, months=1)
    result=run_stress_test(toy(), shock)
    assert result[result.agent_id=="A"].iloc[0].choice=="uncertain"
