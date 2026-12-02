"""Business-founder validation prompts tied to scenario assumptions.

These are static prompt templates, not LLM-created market evidence.
"""
from __future__ import annotations


def next_customer_tests(shock, behavior: dict, finance: dict) -> list[dict]:
    brand = shock.target_brand
    p = shock.target_price_pct
    return [
        {"theme":"Pricing acceptance", "question":f"Would real {brand} buyers continue purchasing at a {p:g}% higher shelf price?", "prepare":"Show the old and new prices to 3-5 real target buyers; record what they choose with actual alternatives visible."},
        {"theme":"Competitive substitutes", "question":f"Which rival beverage would buyers actually choose if {brand} becomes less attractive?", "prepare":"Test choices with real current shelf prices; note brand and product size. Our model cannot verify competitor conversion."},
        {"theme":"Budget pressure", "question":"Which customer segment is most likely to reduce frequency when discretionary budgets tighten?", "prepare":"Ask customers about past reductions in purchases. Compare panel outcomes with real category usage and note survey coverage."},
        {"theme":"Economics", "question":"Would a price increase offset lower volume after input costs change?", "prepare":"Insert your real unit costs and baseline units. Recalculate several plausible volume scenarios; do not treat this sample as a forecast."},
        {"theme":"The next experiment", "question":"What is the smallest real-world experiment we can run before changing the business?", "prepare":"Pilot a limited-time price or flavor offer with consenting buyers; measure actual units, repeat purchases and reactions."},
    ]
