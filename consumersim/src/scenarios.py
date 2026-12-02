"""Typed, validated market scenarios. Each scenario represents a single hypothetical shock."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

SCENARIO_TYPES = {
    "price_increase": "Price increase",
    "price_decrease": "Price decrease",
    "out_of_stock": "Product out of stock",
    "new_flavor": "New flavor launch",
    "promotion": "Discount / promotion",
}

@dataclass(frozen=True)
class Scenario:
    event: str = "price_increase"
    percent: float = 25.0
    target_brand: str = "Any favorite brand"
    reference_price: float = 3.0
    product_description: str = ""

    def __post_init__(self):
        if self.event not in SCENARIO_TYPES:
            raise ValueError(f"Unsupported event: {self.event}")
        if not 0 <= self.percent <= 100:
            raise ValueError("Percentage must be between 0 and 100")
        if not 0.1 <= self.reference_price <= 30:
            raise ValueError("Reference price must be between $0.10 and $30")
        if len(self.product_description) > 500:
            raise ValueError("Product description too long")

    @property
    def title(self) -> str:
        brand = "favorite product" if self.target_brand == "Any favorite brand" else self.target_brand
        if self.event == "price_increase":
            return f"{brand}: +{self.percent:g}% price"
        if self.event in ("price_decrease", "promotion"):
            return f"{brand}: -{self.percent:g}% price"
        return f"{brand}: {SCENARIO_TYPES[self.event].lower()}"

    def as_dict(self) -> dict:
        return asdict(self)

    def prompt_text(self) -> str:
        product = "your favorite energy drink" if self.target_brand == "Any favorite brand" else f"the energy drink brand {self.target_brand}"
        if self.event == "price_increase":
            return f"The retail price of {product} increases by {self.percent:g}%, while competitors' prices do not change. What do you do?"
        if self.event == "price_decrease":
            return f"The retail price of {product} decreases by {self.percent:g}%, while competitor prices remain unchanged. What do you do?"
        if self.event == "promotion":
            return f"{product} is discounted by {self.percent:g}% for one week. What do you do?"
        if self.event == "out_of_stock":
            return f"{product} is unavailable at your usual shop this week. What do you do?"
        return f"{product} launches a new flavor ({self.product_description or 'a new flavor'}). What do you do?"


def event_id() -> str:
    return datetime.now(timezone.utc).strftime("run_%Y%m%d_%H%M%S_%f")
