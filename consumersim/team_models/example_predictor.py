"""SAFE EXAMPLE ONLY. Not a trained behavioral model.

This demonstrates the exact callable signature that a teammate can implement.
Never insert the held-out +25% response in the input or train on test records.
"""

def predict(profile: dict, scenario: dict) -> dict:
    """Return exactly one candidate decision for a given profile and scenario."""
    if scenario.get("event") != "price_increase":
        return {"choice":"uncertain","reason":"Example implements price increase only"}
    regular=profile.get("typical_price_usd_per_serving")
    ceiling=profile.get("max_price_usd_per_serving")
    try:
        if regular is None or ceiling is None:
            raise ValueError("missing")
        shocked=float(regular)*(1+float(scenario["percent"])/100)
        return {"choice":"switch" if shocked>float(ceiling) else "keep",
                "reason":"Example price-ceiling rule; not validated"}
    except (TypeError, ValueError):
        return {"choice":"uncertain","reason":"Insufficient price information"}
