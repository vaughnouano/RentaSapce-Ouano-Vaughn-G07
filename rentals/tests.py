from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from rentals.models import Booking, Category, RentalItem, Storefront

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


class BookingFlowTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Party & Events")
        self.admin = mk("adm1", User.Role.ADMIN)
        self.owner = mk("own1", User.Role.OWNER, business_name="Party Biz", verification_status=User.Verification.APPROVED)
        self.other_owner = mk("own2", User.Role.OWNER, business_name="Other Biz", verification_status=User.Verification.APPROVED)
        self.customer = mk("cus1", User.Role.CUSTOMER)
        self.other_customer = mk("cus2", User.Role.CUSTOMER)
        self.item = RentalItem.objects.create(
            owner=self.owner,
            category=self.cat,
            title="Event Tent",
            description="10x10 tent",
            daily_rate=Decimal("500.00"),
            quantity=2,
            location="Cebu City",
        )
        self.today = timezone.localdate()

    def test_booking_crud_and_double_booking_prevention(self):
        d1 = self.today + timedelta(days=2)
        d2 = self.today + timedelta(days=4)  # 3 days inclusive

        # Customer creates booking for 2 units (uses full stock)
        self.client.force_login(self.customer)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d1.isoformat(), "end_date": d2.isoformat(), "quantity": 2, "notes": "Morning pickup"},
        )
        b = Booking.objects.get(customer=self.customer, item=self.item)
        self.assertRedirects(r, reverse("booking_detail", args=[b.pk]))
        self.assertEqual(b.total_price, Decimal("3000.00"))  # 3 days * 500 * 2
        self.assertEqual(b.status, Booking.Status.PENDING)

        # Another customer tries overlapping dates -> blocked by double-booking validation
        self.client.force_login(self.other_customer)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d1.isoformat(), "end_date": d2.isoformat(), "quantity": 1},
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Only 0 unit(s) available")
        self.assertEqual(Booking.objects.count(), 1)

        # Original customer edits quantity from 2 to 1 (Update)
        self.client.force_login(self.customer)
        r = self.client.post(
            reverse("booking_edit", args=[b.pk]),
            {"start_date": d1.isoformat(), "end_date": d2.isoformat(), "quantity": 1, "notes": "Updated"},
        )
        self.assertRedirects(r, reverse("booking_detail", args=[b.pk]))
        b.refresh_from_db()
        self.assertEqual(b.total_price, Decimal("1500.00"))

        # Now other_customer CAN book the remaining 1 unit
        self.client.force_login(self.other_customer)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d1.isoformat(), "end_date": d2.isoformat(), "quantity": 1},
        )
        self.assertEqual(Booking.objects.count(), 2)
        b2 = Booking.objects.get(customer=self.other_customer)

        # Customer cancels/deletes pending booking b2 (Delete)
        r = self.client.post(reverse("booking_delete", args=[b2.pk]))
        self.assertRedirects(r, reverse("my_bookings"))
        self.assertFalse(Booking.objects.filter(pk=b2.pk).exists())

    def test_booking_date_validation(self):
        self.client.force_login(self.customer)
        past = self.today - timedelta(days=1)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": past.isoformat(), "end_date": self.today.isoformat(), "quantity": 1},
        )
        self.assertContains(r, "Start date cannot be in the past")

        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {
                "start_date": (self.today + timedelta(days=5)).isoformat(),
                "end_date": (self.today + timedelta(days=3)).isoformat(),
                "quantity": 1,
            },
        )
        self.assertContains(r, "End date must be on or after the start date")

    def test_booking_privacy_and_owner_status_transitions(self):
        d1 = self.today + timedelta(days=1)
        b = Booking.objects.create(
            item=self.item, customer=self.customer, start_date=d1, end_date=d1, quantity=1, total_price=Decimal("500.00")
        )

        # Other customer & other owner get 403 on booking_detail
        self.client.force_login(self.other_customer)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[b.pk])).status_code, 403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[b.pk])).status_code, 403)

        # Admin can view
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[b.pk])).status_code, 200)

        # Owner confirms -> completes
        self.client.force_login(self.owner)
        self.client.post(reverse("booking_update_status", args=[b.pk, "confirm"]))
        b.refresh_from_db()
        self.assertEqual(b.status, Booking.Status.CONFIRMED)

        # Cannot delete item while booking is confirmed
        self.assertRedirects(self.client.post(reverse("item_delete", args=[self.item.pk])), reverse("my_items"))
        self.assertTrue(RentalItem.objects.filter(pk=self.item.pk).exists())

        self.client.post(reverse("booking_update_status", args=[b.pk, "complete"]))
        b.refresh_from_db()
        self.assertEqual(b.status, Booking.Status.COMPLETED)

