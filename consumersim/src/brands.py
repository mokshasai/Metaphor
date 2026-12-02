"""Heuristics for tagging explicitly mentioned brands; never invent brand ownership."""
import re

BRANDS = ["Monster", "Red Bull", "Ghost", "Celsius", "C4", "Alani", "Rockstar", "Gorilla Mind", "Reign", "Bang", "Prime", "NOS", "Bucked Up", "5-hour Energy", "Full Throttle", "Bloom"]


def brand_tags(profile: dict) -> list[str]:
    text = " ".join(str(profile.get(k) or "") for k in ("brands", "favorite_products")).lower()
    found = []
    for brand in BRANDS:
        # A simple word boundary prevents, e.g., 'prime' in 'primed' being tagged.
        if re.search(r"(?<!\w)" + re.escape(brand.lower()) + r"(?!\w)", text):
            found.append(brand)
    return found


def is_exposed(profile: dict, target: str) -> bool:
    return target == "Any favorite brand" or target in brand_tags(profile)
