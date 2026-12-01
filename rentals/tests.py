from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from rentals.models import Category, RentalItem, Storefront

PW = "Str0ng-Pass-123"


def mk(username, role, **kw):
    return User.objects.create_user(username=username, email=f"{username}@x.test", password=PW, role=role, **kw)


class RentalListingTests(TestCase):
    def setUp(self):
        self.cat_party = Category.objects.create(name="Party & Events")
        self.cat_audio = Category.objects.create(name="Audio & Sound")
        self.owner = mk("owner1", User.Role.OWNER, business_name="Owner One", verification_status=User.Verification.APPROVED)
        self.other_owner = mk("owner2", User.Role.OWNER, business_name="Owner Two", verification_status=User.Verification.APPROVED)
        self.pending_owner = mk("pending_o", User.Role.OWNER, business_name="Pending Biz", verification_status=User.Verification.PENDING)
        self.customer = mk("cust1", User.Role.CUSTOMER)

    def test_browse_requires_login(self):
        r = self.client.get(reverse("browse_items"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("login"), r.url)

    def test_owner_storefront_and_item_crud(self):
        self.client.force_login(self.owner)
        # Create storefront
        r = self.client.post(
            reverse("storefront_edit"),
            {"name": "Olivia's Store", "tagline": "Best gear", "location": "Cebu City", "contact_phone": "09171234567"},
        )
        self.assertRedirects(r, reverse("storefront_detail", args=[self.owner.pk]))
        self.assertTrue(Storefront.objects.filter(owner=self.owner, name="Olivia's Store").exists())

        # Create rental item
        r = self.client.post(
            reverse("item_create"),
            {
                "title": "Canopy Tent",
                "category": self.cat_party.pk,
                "daily_rate": "500.00",
                "quantity": 2,
                "location": "Cebu City",
                "description": "Waterproof tent",
                "rental_terms": "Valid ID required",
                "is_active": True,
            },
        )
        self.assertRedirects(r, reverse("my_items"))
        item = RentalItem.objects.get(title="Canopy Tent")
        self.assertEqual(item.owner, self.owner)
        self.assertEqual(item.daily_rate, Decimal("500.00"))

        # Edit rental item
        r = self.client.post(
            reverse("item_edit", args=[item.pk]),
            {
                "title": "Canopy Tent Pro",
                "category": self.cat_party.pk,
                "daily_rate": "650.00",
                "quantity": 3,
                "location": "Mandaue City",
                "description": "Updated waterproof tent",
                "rental_terms": "Valid ID required",
                "is_active": True,
            },
        )
        self.assertRedirects(r, reverse("my_items"))
        item.refresh_from_db()
        self.assertEqual(item.title, "Canopy Tent Pro")
        self.assertEqual(item.quantity, 3)

        # Delete rental item
        r = self.client.post(reverse("item_delete", args=[item.pk]))
        self.assertRedirects(r, reverse("my_items"))
        self.assertFalse(RentalItem.objects.filter(pk=item.pk).exists())

    def test_unapproved_owner_cannot_create_item(self):
        self.client.force_login(self.pending_owner)
        r = self.client.get(reverse("item_create"))
        self.assertRedirects(r, reverse("dashboard_owner"))

    def test_customer_cannot_access_owner_listing_views(self):
        self.client.force_login(self.customer)
        for name in ("my_items", "item_create", "storefront_edit"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)

    def test_owner_cannot_edit_or_delete_other_owners_item(self):
        item = RentalItem.objects.create(
            owner=self.other_owner,
            category=self.cat_audio,
            title="Speaker",
            description="Loud",
            daily_rate=Decimal("400.00"),
            quantity=1,
            location="Cebu City",
        )
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("item_edit", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("item_delete", args=[item.pk])).status_code, 404)

    def test_item_validation_rejects_invalid_rate_and_quantity(self):
        self.client.force_login(self.owner)
        r = self.client.post(
            reverse("item_create"),
            {
                "title": "Bad Item",
                "category": self.cat_party.pk,
                "daily_rate": "0",
                "quantity": 0,
                "location": "Cebu City",
                "description": "Invalid",
                "is_active": True,
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertFalse(RentalItem.objects.filter(title="Bad Item").exists())

    def test_browse_search_and_filter(self):
        RentalItem.objects.create(
            owner=self.owner,
            category=self.cat_party,
            title="White Monoblock Chairs",
            description="Set of 20 chairs",
            daily_rate=Decimal("300.00"),
            quantity=5,
            location="Cebu City",
        )
        RentalItem.objects.create(
            owner=self.owner,
            category=self.cat_audio,
            title="PA Speaker",
            description="Bluetooth speaker",
            daily_rate=Decimal("800.00"),
            quantity=2,
            location="Mandaue City",
        )
        self.client.force_login(self.customer)
        r = self.client.get(reverse("browse_items"), {"q": "Chairs"})
        self.assertContains(r, "White Monoblock Chairs")
        self.assertNotContains(r, "PA Speaker")

        r = self.client.get(reverse("browse_items"), {"category": self.cat_audio.slug})
        self.assertContains(r, "PA Speaker")
        self.assertNotContains(r, "White Monoblock Chairs")

        r = self.client.get(reverse("browse_items"), {"location": "Mandaue"})
        self.assertContains(r, "PA Speaker")
        self.assertNotContains(r, "White Monoblock Chairs")
