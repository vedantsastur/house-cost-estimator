"""
Estimator forms.
"""

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Estimate, LocationPricing, MaterialOption


class EstimateForm(forms.ModelForm):
    """Create/update an estimate; business totals are computed server-side."""

    class Meta:
        model = Estimate
        fields = [
            "title",
            "plot_sqft",
            "num_floors",
            "bedrooms",
            "kitchens",
            "bathrooms",
            "quality",
            "location",
            "cement",
            "steel",
            "flooring",
            "budget_amount",
            "notes",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "plot_sqft": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0"}),
            "num_floors": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
            "bedrooms": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "kitchens": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "bathrooms": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "quality": forms.Select(attrs={"class": "form-select"}),
            "location": forms.Select(attrs={"class": "form-select"}),
            "cement": forms.Select(attrs={"class": "form-select"}),
            "steel": forms.Select(attrs={"class": "form-select"}),
            "flooring": forms.Select(attrs={"class": "form-select"}),
            "budget_amount": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0", "placeholder": _("Optional")}
            ),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].queryset = LocationPricing.objects.filter(is_active=True)
        self.fields["cement"].queryset = MaterialOption.objects.filter(
            category=MaterialOption.Category.CEMENT,
            is_active=True,
        )
        self.fields["steel"].queryset = MaterialOption.objects.filter(
            category=MaterialOption.Category.STEEL,
            is_active=True,
        )
        self.fields["flooring"].queryset = MaterialOption.objects.filter(
            category=MaterialOption.Category.FLOORING,
            is_active=True,
        )

    def clean_budget_amount(self):
        val = self.cleaned_data.get("budget_amount")
        if val is None:
            return None
        if val <= 0:
            return None
        return val


def compute_from_cleaned_form(cleaned: dict):
    """Run cost engine from validated form data (no model instance required)."""
    from estimator.services.cost_engine import CostEngine

    return CostEngine.compute(
        plot_sqft=cleaned["plot_sqft"],
        num_floors=int(cleaned["num_floors"]),
        bedrooms=int(cleaned["bedrooms"]),
        kitchens=int(cleaned["kitchens"]),
        bathrooms=int(cleaned["bathrooms"]),
        quality=cleaned["quality"],
        location=cleaned["location"],
        cement=cleaned["cement"],
        steel=cleaned["steel"],
        flooring=cleaned["flooring"],
        budget_amount=cleaned.get("budget_amount") or None,
    )
