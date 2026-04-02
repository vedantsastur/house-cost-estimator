"""
Load sample locations and material options for development / demos.

Usage: python manage.py seed_sample_data
"""

from decimal import Decimal

from django.core.management.base import BaseCommand

from estimator.models import LocationPricing, MaterialOption


class Command(BaseCommand):
    help = "Create sample LocationPricing and MaterialOption rows if missing."

    def handle(self, *args, **options):
        locs = [
            ("Mumbai", "mumbai", "Maharashtra", Decimal("1.350")),
            ("Delhi NCR", "delhi-ncr", "Delhi", Decimal("1.280")),
            ("Bangalore", "bangalore", "Karnataka", Decimal("1.220")),
            ("Hyderabad", "hyderabad", "Telangana", Decimal("1.100")),
            ("Pune", "pune", "Maharashtra", Decimal("1.150")),
            ("Tier-2 City", "tier-2-city", "India", Decimal("0.920")),
        ]
        for i, (name, slug, region, mult) in enumerate(locs):
            LocationPricing.objects.get_or_create(
                slug=slug,
                defaults={
                    "city_name": name,
                    "region": region,
                    "cost_multiplier": mult,
                    "sort_order": i,
                },
            )
        self.stdout.write(self.style.SUCCESS(f"Locations: {LocationPricing.objects.count()}"))

        mats = [
            (MaterialOption.Category.CEMENT, "OPC 43", "opc-43", Decimal("0.950")),
            (MaterialOption.Category.CEMENT, "OPC 53", "opc-53", Decimal("1.000")),
            (MaterialOption.Category.CEMENT, "PPC", "ppc", Decimal("0.980")),
            (MaterialOption.Category.STEEL, "Fe415", "fe415", Decimal("0.960")),
            (MaterialOption.Category.STEEL, "Fe500", "fe500", Decimal("1.000")),
            (MaterialOption.Category.STEEL, "Fe550", "fe550", Decimal("1.080")),
            (MaterialOption.Category.FLOORING, "Ceramic", "ceramic", Decimal("0.920")),
            (MaterialOption.Category.FLOORING, "Vitrified", "vitrified", Decimal("1.000")),
            (MaterialOption.Category.FLOORING, "Marble", "marble", Decimal("1.250")),
        ]
        for cat, name, slug, mult in mats:
            MaterialOption.objects.get_or_create(
                category=cat,
                slug=slug,
                defaults={"name": name, "price_multiplier": mult},
            )
        self.stdout.write(self.style.SUCCESS(f"Materials: {MaterialOption.objects.count()}"))
