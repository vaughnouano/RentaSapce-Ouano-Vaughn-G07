from decimal import Decimal

from django.core.management.base import BaseCommand

from accounts.models import User
from rentals.models import Category, RentalItem, Storefront

DEMO = [
    dict(username="admin", email="admin@rentaspace.test", role="admin", first_name="Site", last_name="Admin",
         is_staff=True, is_superuser=True),
    dict(username="owner", email="owner@rentaspace.test", role="owner", first_name="Olivia", last_name="Owner",
         business_name="Olivia's Party Rentals", verification_status="approved"),
    dict(username="customer", email="customer@rentaspace.test", role="customer", first_name="Carlo", last_name="Renter"),
]

CATEGORIES = [
    "Party & Events",
    "Photography & Video",
    "Audio & Sound",
    "Tools & Equipment",
    "Camping & Outdoors",
    "Vehicles & Transport",
]


class Command(BaseCommand):
    help = "Create demo admin / owner / customer accounts and sample rental listings (password: RentaSpace123!)"

    def handle(self, *args, **opts):
        users = {}
        for d in DEMO:
            u, created = User.objects.get_or_create(username=d["username"], defaults=d)
            u.set_password("RentaSpace123!")
            u.save()
            users[u.username] = u
            self.stdout.write(f"{'created' if created else 'reset  '} {u.username:9s} {u.role}")

        cats = {}
        for name in CATEGORIES:
            cat, _ = Category.objects.get_or_create(name=name)
            cats[name] = cat

        owner = users["owner"]
        sf, _ = Storefront.objects.get_or_create(
            owner=owner,
            defaults=dict(
                name="Olivia's Party Rentals",
                tagline="Tables, chairs, lights, and event gear in Cebu.",
                description="Reliable event and party equipment rentals for birthdays, weddings, and local gatherings.",
                location="Cebu City",
                contact_phone="09171234567",
            ),
        )
        sample_items = [
            dict(
                title="10x10 Pop-up Event Canopy Tent",
                category=cats["Party & Events"],
                daily_rate=Decimal("650.00"),
                quantity=3,
                location="Cebu City",
                description="Sturdy waterproof 10x10ft canopy tent ideal for outdoor parties and pop-up booths.",
                rental_terms="Valid ID required upon pickup. Return clean and dry.",
            ),
            dict(
                title="Portable Bluetooth PA Speaker Set (with 2 Mics)",
                category=cats["Audio & Sound"],
                daily_rate=Decimal("850.00"),
                quantity=2,
                location="Cebu City",
                description="High-output portable PA system with two wireless microphones and stand.",
                rental_terms="Pickup in Cebu City. Late returns incur 50% daily rate per extra day.",
            ),
            dict(
                title="Mirrorless Camera Kit (24-70mm Lens)",
                category=cats["Photography & Video"],
                daily_rate=Decimal("1500.00"),
                quantity=1,
                location="Mandaue City",
                description="Full-frame mirrorless camera with 24-70mm lens, 2 batteries, and carry bag.",
                rental_terms="Two valid IDs required upon handover. Handle with care.",
            ),
        ]
        for item_data in sample_items:
            RentalItem.objects.get_or_create(
                owner=owner,
                title=item_data["title"],
                defaults={**item_data, "storefront": sf},
            )

        self.stdout.write(self.style.SUCCESS("Demo password for all: RentaSpace123!"))
