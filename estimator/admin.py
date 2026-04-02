"""
Django admin for estimator models.
"""

from django.contrib import admin

from .models import CostBreakdown, Estimate, LocationPricing, MaterialOption


@admin.register(LocationPricing)
class LocationPricingAdmin(admin.ModelAdmin):
    list_display = ("city_name", "region", "cost_multiplier", "is_active", "sort_order")
    list_filter = ("is_active",)
    search_fields = ("city_name", "region")
    prepopulated_fields = {"slug": ("city_name",)}


@admin.register(MaterialOption)
class MaterialOptionAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price_multiplier", "is_active", "sort_order")
    list_filter = ("category", "is_active")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


class CostBreakdownInline(admin.TabularInline):
    model = CostBreakdown
    extra = 0
    readonly_fields = ("category", "label", "amount", "sort_order")
    can_delete = False


@admin.register(Estimate)
class EstimateAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "total_cost", "quality", "location", "updated_at")
    list_filter = ("quality", "location")
    search_fields = ("title", "user__username")
    readonly_fields = (
        "built_up_sqft",
        "cost_per_sqft",
        "total_cost",
        "construction_days",
        "budget_recommendation_sqft",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("user",)
    inlines = [CostBreakdownInline]


@admin.register(CostBreakdown)
class CostBreakdownAdmin(admin.ModelAdmin):
    list_display = ("estimate", "category", "label", "amount")
    list_filter = ("category",)
