"""
Domain models for construction estimates, pricing, and materials.
"""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _


class LocationPricing(models.Model):
    """
    City-based cost multiplier applied to base quality rates.
    Admin-managed; higher values reflect higher regional construction costs.
    """

    city_name = models.CharField(_("city name"), max_length=128)
    slug = models.SlugField(max_length=140, unique=True)
    region = models.CharField(_("region / state"), max_length=128, blank=True)
    cost_multiplier = models.DecimalField(
        _("cost multiplier"),
        max_digits=6,
        decimal_places=3,
        default=Decimal("1.000"),
        help_text=_("1.0 = baseline; e.g. 1.15 for +15% cost in that city."),
    )
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "city_name"]
        verbose_name = _("location pricing")
        verbose_name_plural = _("location pricing")

    def __str__(self):
        return f"{self.city_name} (×{self.cost_multiplier})"


class MaterialOption(models.Model):
    """Selectable cement, steel, or flooring option with price impact."""

    class Category(models.TextChoices):
        CEMENT = "cement", _("Cement")
        STEEL = "steel", _("Steel")
        FLOORING = "flooring", _("Flooring")

    name = models.CharField(max_length=128)
    slug = models.SlugField(max_length=140)
    category = models.CharField(
        max_length=32,
        choices=Category.choices,
    )
    price_multiplier = models.DecimalField(
        _("price multiplier"),
        max_digits=6,
        decimal_places=3,
        default=Decimal("1.000"),
        help_text=_("Applies to material portion of the estimate."),
    )
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["category", "sort_order", "name"]
        unique_together = [["category", "slug"]]
        verbose_name = _("material option")
        verbose_name_plural = _("material options")

    def __str__(self):
        return f"{self.get_category_display()}: {self.name}"


class Estimate(models.Model):
    """Single saved construction cost estimate owned by a user."""

    class Quality(models.TextChoices):
        BASIC = "basic", _("Basic")
        STANDARD = "standard", _("Standard")
        PREMIUM = "premium", _("Premium")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="estimates",
    )
    title = models.CharField(max_length=200, default="New estimate")
    plot_sqft = models.DecimalField(
        _("plot size (sq ft)"),
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    num_floors = models.PositiveIntegerField(_("number of floors"), default=1)
    bedrooms = models.PositiveIntegerField(default=1)
    kitchens = models.PositiveIntegerField(default=1)
    bathrooms = models.PositiveIntegerField(default=1)
    quality = models.CharField(
        max_length=16,
        choices=Quality.choices,
        default=Quality.STANDARD,
    )
    location = models.ForeignKey(
        LocationPricing,
        on_delete=models.PROTECT,
        related_name="estimates",
    )
    cement = models.ForeignKey(
        MaterialOption,
        on_delete=models.PROTECT,
        related_name="estimates_cement",
        limit_choices_to={"category": MaterialOption.Category.CEMENT},
    )
    steel = models.ForeignKey(
        MaterialOption,
        on_delete=models.PROTECT,
        related_name="estimates_steel",
        limit_choices_to={"category": MaterialOption.Category.STEEL},
    )
    flooring = models.ForeignKey(
        MaterialOption,
        on_delete=models.PROTECT,
        related_name="estimates_flooring",
        limit_choices_to={"category": MaterialOption.Category.FLOORING},
    )
    # Optional: user budget for recommendation (stored for display)
    budget_amount = models.DecimalField(
        _("budget (optional)"),
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    # Computed fields (persisted for history / PDF)
    built_up_sqft = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0"),
    )
    cost_per_sqft = models.DecimalField(
        max_digits=14,
        decimal_places=4,
        default=Decimal("0"),
    )
    total_cost = models.DecimalField(
        max_digits=16,
        decimal_places=2,
        default=Decimal("0"),
    )
    construction_days = models.PositiveIntegerField(default=0)
    budget_recommendation_sqft = models.DecimalField(
        _("max plot area from budget (sq ft)"),
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Suggested max plot size for one floor at current settings."),
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = _("estimate")
        verbose_name_plural = _("estimates")

    def __str__(self):
        return f"{self.title} ({self.user})"


class CostBreakdown(models.Model):
    """Line items for an estimate (category totals)."""

    class Category(models.TextChoices):
        MATERIAL = "material", _("Material")
        LABOR = "labor", _("Labor")
        ELECTRICAL = "electrical", _("Electrical")
        PLUMBING = "plumbing", _("Plumbing")
        MISCELLANEOUS = "miscellaneous", _("Miscellaneous")

    estimate = models.ForeignKey(
        Estimate,
        on_delete=models.CASCADE,
        related_name="breakdown_lines",
    )
    category = models.CharField(max_length=32, choices=Category.choices)
    label = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "pk"]
        verbose_name = _("cost breakdown line")
        verbose_name_plural = _("cost breakdown lines")

    def __str__(self):
        return f"{self.label}: {self.amount}"
