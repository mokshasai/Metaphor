"""Pure financial sensitivity arithmetic (never inferred from agent choices)."""
from dataclasses import dataclass

@dataclass(frozen=True)
class FinanceAssumptions:
    units_millions: float
    revenue_per_unit: float
    variable_cost_per_unit: float
    price_change_percent: float
    volume_change_percent: float

    def calculate(self) -> dict:
        if self.units_millions < 0 or self.revenue_per_unit < 0 or self.variable_cost_per_unit < 0:
            raise ValueError("Units, unit revenue and cost cannot be negative")
        if self.price_change_percent <= -100 or self.volume_change_percent <= -100:
            raise ValueError("Price/volume cannot fall by 100% or more under this model")
        before_revenue=self.units_millions*self.revenue_per_unit
        after_units=self.units_millions*(1+self.volume_change_percent/100)
        after_unit_revenue=self.revenue_per_unit*(1+self.price_change_percent/100)
        after_revenue=after_units*after_unit_revenue
        return {
            "revenue_before_m":before_revenue,"revenue_after_m":after_revenue,
            "contribution_before_m":self.units_millions*(self.revenue_per_unit-self.variable_cost_per_unit),
            "contribution_after_m":after_units*(after_unit_revenue-self.variable_cost_per_unit),
            "revenue_change_pct":100*(after_revenue/before_revenue-1) if before_revenue else None,
        }
