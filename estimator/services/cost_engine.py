"""
Construction cost calculation engine.

All pricing logic lives here — views and models should delegate to :class:`CostEngine`.
Amounts use a generic currency unit; templates label as INR for sample data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from estimator.models import Estimate, LocationPricing, MaterialOption

# Base INR per sq ft (built-up) before location multiplier — by quality tier.
QUALITY_BASE_RATES: dict[str, Decimal] = {
    "basic": Decimal("1650"),
    "standard": Decimal("2200"),
    "premium": Decimal("2950"),
}

# Split of construction subtotal (material + labor + electrical + plumbing) — sums to 0.95; misc is extra 5%.
SUBTOTAL_SHARES = {
    "material": Decimal("0.42"),
    "labor": Decimal("0.33"),
    "electrical": Decimal("0.12"),
    "plumbing": Decimal("0.08"),
}

MISC_SHARE = Decimal("0.05")

# Room density affects electrical & plumbing (more fixtures).
def _room_factor(bedrooms: int, kitchens: int, bathrooms: int) -> Decimal:
    base = Decimal("1.0") + Decimal(bedrooms) * Decimal("0.02")
    base += Decimal(kitchens) * Decimal("0.03") + Decimal(bathrooms) * Decimal("0.025")
    return min(base, Decimal("1.35"))


def _floors_factor(num_floors: int) -> Decimal:
    """Marginal cost for vertical construction."""
    if num_floors <= 1:
        return Decimal("1.0")
    # Each extra floor adds ~8% effective cost (simplified).
    return Decimal("1.0") + Decimal("0.08") * Decimal(num_floors - 1)


def _material_composite(cement: Decimal, steel: Decimal, flooring: Decimal) -> Decimal:
    """Geometric mean of three multipliers — smooth combined effect."""
    # Avoid fractional powers: use average for simplicity and JS parity.
    return (cement + steel + flooring) / Decimal("3")


@dataclass
class EstimateResult:
    """Structured output from the cost engine."""

    built_up_sqft: Decimal
    cost_per_sqft: Decimal
    total_cost: Decimal
    construction_days: int
    budget_recommendation_sqft: Decimal | None
    breakdown: list[dict[str, Any]] = field(default_factory=list)

    def to_json_dict(self) -> dict[str, Any]:
        return {
            "built_up_sqft": str(self.built_up_sqft),
            "cost_per_sqft": str(self.cost_per_sqft),
            "total_cost": str(self.total_cost),
            "construction_days": self.construction_days,
            "budget_recommendation_sqft": (
                str(self.budget_recommendation_sqft) if self.budget_recommendation_sqft is not None else None
            ),
            "breakdown": self.breakdown,
        }


class CostEngine:
    """
    Stateless calculator. Use :meth:`compute` with model instances or raw values.
    """

    @classmethod
    def compute_from_estimate(cls, estimate: Estimate) -> EstimateResult:
        return cls.compute(
            plot_sqft=estimate.plot_sqft,
            num_floors=estimate.num_floors,
            bedrooms=estimate.bedrooms,
            kitchens=estimate.kitchens,
            bathrooms=estimate.bathrooms,
            quality=estimate.quality,
            location=estimate.location,
            cement=estimate.cement,
            steel=estimate.steel,
            flooring=estimate.flooring,
            budget_amount=estimate.budget_amount,
        )

    @classmethod
    def compute(
        cls,
        plot_sqft: Decimal,
        num_floors: int,
        bedrooms: int,
        kitchens: int,
        bathrooms: int,
        quality: str,
        location: LocationPricing,
        cement: MaterialOption,
        steel: MaterialOption,
        flooring: MaterialOption,
        budget_amount: Decimal | None = None,
    ) -> EstimateResult:
        plot_sqft = Decimal(plot_sqft)
        built_up = plot_sqft * Decimal(num_floors)

        base_rate = QUALITY_BASE_RATES.get(quality, QUALITY_BASE_RATES["standard"])
        loc_mult = location.cost_multiplier
        rf = _room_factor(bedrooms, kitchens, bathrooms)
        ff = _floors_factor(num_floors)
        mat_comp = _material_composite(
            cement.price_multiplier,
            steel.price_multiplier,
            flooring.price_multiplier,
        )

        # Effective rate per sqft (before splitting) — encapsulates quality, location, rooms, floors, materials.
        effective_rate = base_rate * loc_mult * rf * ff * mat_comp
        cost_per_sqft = effective_rate

        # Gross construction value before misc.
        subtotal_core = built_up * effective_rate

        material_amt = subtotal_core * SUBTOTAL_SHARES["material"]
        labor_amt = subtotal_core * SUBTOTAL_SHARES["labor"]
        electrical_amt = subtotal_core * SUBTOTAL_SHARES["electrical"]
        plumbing_amt = subtotal_core * SUBTOTAL_SHARES["plumbing"]

        pre_misc_sum = material_amt + labor_amt + electrical_amt + plumbing_amt
        misc_amt = pre_misc_sum * MISC_SHARE / (Decimal("1") - MISC_SHARE)
        total = pre_misc_sum + misc_amt

        breakdown = [
            {
                "key": "material",
                "label": "Material",
                "amount": material_amt.quantize(Decimal("0.01")),
            },
            {
                "key": "labor",
                "label": "Labor",
                "amount": labor_amt.quantize(Decimal("0.01")),
            },
            {
                "key": "electrical",
                "label": "Electrical",
                "amount": electrical_amt.quantize(Decimal("0.01")),
            },
            {
                "key": "plumbing",
                "label": "Plumbing",
                "amount": plumbing_amt.quantize(Decimal("0.01")),
            },
            {
                "key": "miscellaneous",
                "label": "Miscellaneous",
                "amount": misc_amt.quantize(Decimal("0.01")),
            },
        ]

        # Construction duration: baseline + area + floors + bathrooms.
        days = 45 + int(built_up / Decimal("120")) + (num_floors - 1) * 30 + bathrooms * 5
        days = max(days, 30)

        budget_rec = None
        if budget_amount is not None and budget_amount > 0 and effective_rate > 0:
            # Max single-floor plot area that fits budget at same quality/settings (approx).
            budget_rec = (budget_amount / (effective_rate * Decimal(num_floors))).quantize(Decimal("0.01"))

        return EstimateResult(
            built_up_sqft=built_up.quantize(Decimal("0.01")),
            cost_per_sqft=cost_per_sqft.quantize(Decimal("0.0001")),
            total_cost=total.quantize(Decimal("0.01")),
            construction_days=days,
            budget_recommendation_sqft=budget_rec,
            breakdown=breakdown,
        )


def apply_result_to_estimate(estimate: Estimate, result: EstimateResult) -> None:
    """Update estimate scalar fields from result (caller saves)."""
    estimate.built_up_sqft = result.built_up_sqft
    estimate.cost_per_sqft = result.cost_per_sqft
    estimate.total_cost = result.total_cost
    estimate.construction_days = result.construction_days
    estimate.budget_recommendation_sqft = result.budget_recommendation_sqft


def replace_breakdown_lines(estimate: Estimate, result: EstimateResult) -> None:
    """Replace CostBreakdown rows for an estimate."""
    from estimator.models import CostBreakdown

    estimate.breakdown_lines.all().delete()
    mapping = {
        "material": CostBreakdown.Category.MATERIAL,
        "labor": CostBreakdown.Category.LABOR,
        "electrical": CostBreakdown.Category.ELECTRICAL,
        "plumbing": CostBreakdown.Category.PLUMBING,
        "miscellaneous": CostBreakdown.Category.MISCELLANEOUS,
    }
    lines = []
    for i, row in enumerate(result.breakdown):
        key = row["key"]
        lines.append(
            CostBreakdown(
                estimate=estimate,
                category=mapping.get(key, CostBreakdown.Category.MISCELLANEOUS),
                label=row["label"],
                amount=row["amount"],
                sort_order=i,
            )
        )
    CostBreakdown.objects.bulk_create(lines)
