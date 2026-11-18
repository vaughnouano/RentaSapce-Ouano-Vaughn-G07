from django.core.management.base import BaseCommand

from accounts.models import User

DEMO = [
    dict(username="admin", email="admin@rentaspace.test", role="admin", first_name="Site", last_name="Admin",
         is_staff=True, is_superuser=True),
    dict(username="owner", email="owner@rentaspace.test", role="owner", first_name="Olivia", last_name="Owner",
         business_name="Olivia's Party Rentals", verification_status="approved"),
    dict(username="customer", email="customer@rentaspace.test", role="customer", first_name="Carlo", last_name="Renter"),
]


class Command(BaseCommand):
    help = "Create demo admin / owner / customer accounts (password: RentaSpace123!)"

    def handle(self, *args, **opts):
        for d in DEMO:
            u, created = User.objects.get_or_create(username=d["username"], defaults=d)
            u.set_password("RentaSpace123!")
            u.save()
            self.stdout.write(f"{'created' if created else 'reset  '} {u.username:9s} {u.role}")
        self.stdout.write(self.style.SUCCESS("Demo password for all: RentaSpace123!"))
