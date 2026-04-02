"""Tests for cost engine and estimator models."""

from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from estimator.models import Estimate, LocationPricing, MaterialOption
from estimator.services.cost_engine import CostEngine


class CostEngineTest(TestCase):
    """Unit tests for :class:`~estimator.services.cost_engine.CostEngine`."""

    def setUp(self):
        self.location = LocationPricing.objects.create(
            city_name="Testville",
            slug="testville",
            cost_multiplier=Decimal("1.000"),
        )
        self.cement = MaterialOption.objects.create(
            name="OPC 53",
            slug="opc-53",
            category=MaterialOption.Category.CEMENT,
            price_multiplier=Decimal("1.000"),
        )
        self.steel = MaterialOption.objects.create(
            name="Fe500",
            slug="fe500",
            category=MaterialOption.Category.STEEL,
            price_multiplier=Decimal("1.000"),
        )
        self.flooring = MaterialOption.objects.create(
            name="Vitrified",
            slug="vitrified",
            category=MaterialOption.Category.FLOORING,
            price_multiplier=Decimal("1.000"),
        )

    def test_compute_positive_total(self):
        result = CostEngine.compute(
            plot_sqft=Decimal("1000"),
            num_floors=2,
            bedrooms=3,
            kitchens=1,
            bathrooms=2,
            quality="standard",
            location=self.location,
            cement=self.cement,
            steel=self.steel,
            flooring=self.flooring,
            budget_amount=Decimal("5000000"),
        )
        self.assertGreater(result.total_cost, 0)
        self.assertEqual(result.built_up_sqft, Decimal("2000.00"))
        self.assertGreaterEqual(result.construction_days, 30)
        self.assertEqual(len(result.breakdown), 5)

    def test_estimate_persist_breakdown(self):
        user = User.objects.create_user("t1", "t1@example.com", "pass12345")
        est = Estimate.objects.create(
            user=user,
            title="T",
            plot_sqft=Decimal("500"),
            num_floors=1,
            bedrooms=2,
            kitchens=1,
            bathrooms=1,
            quality=Estimate.Quality.BASIC,
            location=self.location,
            cement=self.cement,
            steel=self.steel,
            flooring=self.flooring,
        )
        from estimator.services.cost_engine import apply_result_to_estimate, replace_breakdown_lines

        r = CostEngine.compute_from_estimate(est)
        apply_result_to_estimate(est, r)
        est.save()
        replace_breakdown_lines(est, r)
        self.assertEqual(est.breakdown_lines.count(), 5)
