from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import User
from rentals.models import Booking, Category, RentalItem, Storefront

PW = "Str0ng-Pass-123"


def _make_png(name="item.png"):
    buf = BytesIO()
    Image.new("RGB", (12, 12), color=(79, 70, 229)).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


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


class CoreFeatureHardeningTests(TestCase):
    def setUp(self):
        self.cat = Category.objects.create(name="Audio & Sound")
        self.owner = mk(
            "hard_own1",
            User.Role.OWNER,
            business_name="Sound Pro",
            verification_status=User.Verification.APPROVED,
        )
        self.other_owner = mk(
            "hard_own2",
            User.Role.OWNER,
            business_name="Other Sound",
            verification_status=User.Verification.APPROVED,
        )
        self.pending_owner = mk(
            "hard_pending",
            User.Role.OWNER,
            business_name="Pending Sound",
            verification_status=User.Verification.PENDING,
        )
        self.customer = mk("hard_cust1", User.Role.CUSTOMER)
        self.other_customer = mk("hard_cust2", User.Role.CUSTOMER)
        self.item = RentalItem.objects.create(
            owner=self.owner,
            category=self.cat,
            title="PA Speaker Pro",
            description="Loud speaker kit",
            daily_rate=Decimal("750.00"),
            quantity=2,
            location="Cebu City",
        )
        self.today = timezone.localdate()

    def test_create_booking_valid(self):
        d1 = self.today + timedelta(days=3)
        d2 = self.today + timedelta(days=5)
        self.client.force_login(self.customer)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d1.isoformat(), "end_date": d2.isoformat(), "quantity": 1, "notes": "9am pickup"},
        )
        booking = Booking.objects.get(customer=self.customer, item=self.item)
        self.assertRedirects(r, reverse("booking_detail", args=[booking.pk]))
        self.assertEqual(booking.total_price, Decimal("2250.00"))
        self.assertEqual(booking.status, Booking.Status.PENDING)

    def test_create_booking_invalid_inputs(self):
        self.client.force_login(self.customer)
        # Missing dates / non-numeric quantity
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": "", "end_date": "", "quantity": "abc"},
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Could not complete reservation")
        self.assertEqual(Booking.objects.count(), 0)

        # Duration > 365 days rejected server-side
        d1 = self.today + timedelta(days=2)
        d_long = d1 + timedelta(days=400)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d1.isoformat(), "end_date": d_long.isoformat(), "quantity": 1},
        )
        self.assertContains(r, "cannot exceed 365 days")
        self.assertEqual(Booking.objects.count(), 0)

        # Far-future start date > 730 days rejected
        d_far = self.today + timedelta(days=800)
        r = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d_far.isoformat(), "end_date": d_far.isoformat(), "quantity": 1},
        )
        self.assertContains(r, "more than 730 days")
        self.assertEqual(Booking.objects.count(), 0)

        # Whitespace-only item title rejected server-side
        self.client.force_login(self.owner)
        r = self.client.post(
            reverse("item_create"),
            {
                "title": "   ",
                "category": self.cat.pk,
                "daily_rate": "200.00",
                "quantity": 1,
                "location": "   ",
                "description": "Valid desc",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Please fix the errors below")

    def test_double_booking_rejected_and_non_overlapping_allowed(self):
        # Two separate single-day bookings of 1 unit each on day +2 and day +4 (item has quantity=2)
        d_day2 = self.today + timedelta(days=2)
        d_day4 = self.today + timedelta(days=4)
        Booking.objects.create(
            item=self.item,
            customer=self.customer,
            start_date=d_day2,
            end_date=d_day2,
            quantity=1,
            total_price=Decimal("750.00"),
        )
        Booking.objects.create(
            item=self.item,
            customer=self.customer,
            start_date=d_day4,
            end_date=d_day4,
            quantity=1,
            total_price=Decimal("750.00"),
        )
        self.client.force_login(self.other_customer)
        # Peak booked across [day2, day4] is 1, so booking 1 unit succeeds
        r_ok = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d_day2.isoformat(), "end_date": d_day4.isoformat(), "quantity": 1},
        )
        self.assertEqual(r_ok.status_code, 302)
        # Now day2 has 2/2 booked, so requesting 1 more unit is blocked
        r_blocked = self.client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d_day2.isoformat(), "end_date": d_day4.isoformat(), "quantity": 1},
        )
        self.assertEqual(r_blocked.status_code, 200)
        self.assertContains(r_blocked, "Only 0 unit(s) available")

    def test_all_core_views_require_login(self):
        d1 = self.today + timedelta(days=1)
        b = Booking.objects.create(
            item=self.item, customer=self.customer, start_date=d1, end_date=d1, quantity=1, total_price=Decimal("750.00")
        )
        get_urls = [
            reverse("browse_items"),
            reverse("item_detail", args=[self.item.pk]),
            reverse("storefront_detail", args=[self.owner.pk]),
            reverse("storefront_edit"),
            reverse("my_items"),
            reverse("item_create"),
            reverse("item_edit", args=[self.item.pk]),
            reverse("item_delete", args=[self.item.pk]),
            reverse("my_bookings"),
            reverse("booking_detail", args=[b.pk]),
            reverse("booking_edit", args=[b.pk]),
            reverse("booking_delete", args=[b.pk]),
            reverse("owner_bookings"),
        ]
        for url in get_urls:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn(reverse("login"), r.url)

        for url in [
            reverse("booking_create", args=[self.item.pk]),
            reverse("booking_update_status", args=[b.pk, "confirm"]),
        ]:
            r = self.client.post(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn(reverse("login"), r.url)

    def test_cannot_access_or_modify_another_users_records(self):
        d1 = self.today + timedelta(days=2)
        b = Booking.objects.create(
            item=self.item, customer=self.customer, start_date=d1, end_date=d1, quantity=1, total_price=Decimal("750.00")
        )
        # Another customer cannot view/edit/cancel booking
        self.client.force_login(self.other_customer)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[b.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("booking_edit", args=[b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("booking_edit", args=[b.pk]), {"start_date": d1.isoformat(), "end_date": d1.isoformat(), "quantity": 1}).status_code, 404)
        self.assertEqual(self.client.post(reverse("booking_delete", args=[b.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("owner_bookings")).status_code, 403)
        self.assertEqual(self.client.post(reverse("booking_update_status", args=[b.pk, "confirm"])).status_code, 403)

        # Another owner cannot update someone else's booking or book items
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(reverse("booking_detail", args=[b.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("booking_update_status", args=[b.pk, "confirm"])).status_code, 404)
        self.assertEqual(
            self.client.post(
                reverse("booking_create", args=[self.item.pk]),
                {"start_date": d1.isoformat(), "end_date": d1.isoformat(), "quantity": 1},
            ).status_code,
            403,
        )

    @override_settings(DEBUG=False)
    def test_invalid_ids_and_urls_return_custom_404(self):
        self.client.force_login(self.customer)
        for url in [
            reverse("item_detail", args=[999999]),
            reverse("booking_detail", args=[999999]),
            reverse("storefront_detail", args=[999999]),
            "/rentals/items/not-an-id/",
        ]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 404, url)
            self.assertContains(r, "404 - Page not found", status_code=404)
            self.assertNotContains(r, "Traceback", status_code=404)

    def test_item_delete_with_historical_bookings_does_not_crash(self):
        d1 = self.today + timedelta(days=1)
        Booking.objects.create(
            item=self.item,
            customer=self.customer,
            start_date=d1,
            end_date=d1,
            quantity=1,
            total_price=Decimal("750.00"),
            status=Booking.Status.COMPLETED,
        )
        self.client.force_login(self.owner)
        r = self.client.post(reverse("item_delete", args=[self.item.pk]), follow=True)
        self.assertRedirects(r, reverse("my_items"))
        self.assertContains(r, "past booking records")
        self.assertTrue(RentalItem.objects.filter(pk=self.item.pk).exists())

    def test_cannot_reduce_item_quantity_below_active_bookings(self):
        d1 = self.today + timedelta(days=3)
        Booking.objects.create(
            item=self.item,
            customer=self.customer,
            start_date=d1,
            end_date=d1,
            quantity=2,
            total_price=Decimal("1500.00"),
            status=Booking.Status.CONFIRMED,
        )
        self.client.force_login(self.owner)
        r = self.client.post(
            reverse("item_edit", args=[self.item.pk]),
            {
                "title": self.item.title,
                "category": self.cat.pk,
                "daily_rate": "750.00",
                "quantity": 1,
                "location": "Cebu City",
                "description": "Loud speaker kit",
                "is_active": True,
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "already reserved in active bookings")
        self.item.refresh_from_db()
        self.assertEqual(self.item.quantity, 2)

    def test_post_only_mutations_and_csrf_enforced(self):
        d1 = self.today + timedelta(days=2)
        b = Booking.objects.create(
            item=self.item, customer=self.customer, start_date=d1, end_date=d1, quantity=1, total_price=Decimal("750.00")
        )
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse("booking_create", args=[self.item.pk])).status_code, 405)

        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("booking_update_status", args=[b.pk, "confirm"])).status_code, 405)

        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.customer)
        r_csrf = csrf_client.post(
            reverse("booking_create", args=[self.item.pk]),
            {"start_date": d1.isoformat(), "end_date": d1.isoformat(), "quantity": 1},
        )
        self.assertEqual(r_csrf.status_code, 403)

    def test_spoofed_image_upload_rejected_on_item_and_storefront(self):
        self.client.force_login(self.owner)
        bad_file = SimpleUploadedFile("fake.jpg", b"not real jpeg bytes", content_type="image/jpeg")
        r = self.client.post(
            reverse("item_create"),
            {
                "title": "Fake Photo Item",
                "category": self.cat.pk,
                "daily_rate": "500.00",
                "quantity": 1,
                "location": "Cebu City",
                "description": "Desc",
                "photo": bad_file,
                "is_active": True,
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Upload a valid image")
        self.assertFalse(RentalItem.objects.filter(title="Fake Photo Item").exists())

        # Valid GIF bytes with .gif extension rejected by allowed extension whitelist
        gif_buf = BytesIO()
        Image.new("RGB", (10, 10), color=(79, 70, 229)).save(gif_buf, format="GIF")
        gif_file = SimpleUploadedFile("anim.gif", gif_buf.getvalue(), content_type="image/gif")
        r_gif = self.client.post(
            reverse("item_create"),
            {
                "title": "GIF Photo Item",
                "category": self.cat.pk,
                "daily_rate": "500.00",
                "quantity": 1,
                "location": "Cebu City",
                "description": "Desc",
                "photo": gif_file,
                "is_active": True,
            },
        )
        self.assertEqual(r_gif.status_code, 200)
        self.assertContains(r_gif, "Upload a JPG, PNG, or WEBP image.")

        r_ok = self.client.post(
            reverse("item_create"),
            {
                "title": "Real Photo Item",
                "category": self.cat.pk,
                "daily_rate": "500.00",
                "quantity": 1,
                "location": "Cebu City",
                "description": "Desc",
                "photo": _make_png(),
                "is_active": True,
            },
        )
        self.assertRedirects(r_ok, reverse("my_items"))
        created = RentalItem.objects.get(title="Real Photo Item")
        created.photo.delete(save=False)

    def test_availability_checker_invalid_inputs(self):
        self.client.force_login(self.customer)
        r1 = self.client.get(reverse("item_detail", args=[self.item.pk]), {"check_start": "2026-12-10"})
        self.assertContains(r1, "select both start and end dates")

        r2 = self.client.get(
            reverse("item_detail", args=[self.item.pk]),
            {"check_start": "bad-date", "check_end": "2026-12-10"},
        )
        self.assertContains(r2, "Invalid date format")

        past = (self.today - timedelta(days=1)).isoformat()
        r3 = self.client.get(
            reverse("item_detail", args=[self.item.pk]),
            {"check_start": past, "check_end": self.today.isoformat()},
        )
        self.assertContains(r3, "Start date cannot be in the past")

    def test_inactive_listing_blocks_booking_create_and_edit(self):
        d1 = self.today + timedelta(days=2)
        b = Booking.objects.create(
            item=self.item, customer=self.customer, start_date=d1, end_date=d1, quantity=1, total_price=Decimal("750.00")
        )
        self.item.is_active = False
        self.item.save(update_fields=["is_active"])

        self.client.force_login(self.customer)
        self.assertEqual(
            self.client.post(
                reverse("booking_create", args=[self.item.pk]),
                {"start_date": d1.isoformat(), "end_date": d1.isoformat(), "quantity": 1},
            ).status_code,
            404,
        )
        r_edit = self.client.get(reverse("booking_edit", args=[b.pk]), follow=True)
        self.assertRedirects(r_edit, reverse("booking_detail", args=[b.pk]))
        self.assertContains(r_edit, "no longer active")

    def test_non_pending_booking_cannot_be_edited_or_cancelled(self):
        d1 = self.today + timedelta(days=2)
        b = Booking.objects.create(
            item=self.item,
            customer=self.customer,
            start_date=d1,
            end_date=d1,
            quantity=1,
            total_price=Decimal("750.00"),
            status=Booking.Status.CONFIRMED,
        )
        self.client.force_login(self.customer)
        r_edit = self.client.post(
            reverse("booking_edit", args=[b.pk]),
            {"start_date": d1.isoformat(), "end_date": d1.isoformat(), "quantity": 2},
            follow=True,
        )
        self.assertRedirects(r_edit, reverse("booking_detail", args=[b.pk]))
        self.assertContains(r_edit, "Only pending reservations can be edited")

        r_del = self.client.post(reverse("booking_delete", args=[b.pk]), follow=True)
        self.assertRedirects(r_del, reverse("booking_detail", args=[b.pk]))
        self.assertContains(r_del, "Only pending reservations can be cancelled")
        self.assertTrue(Booking.objects.filter(pk=b.pk).exists())

    def test_storefront_phone_validation_and_backfill(self):
        self.client.force_login(self.owner)
        r_bad = self.client.post(
            reverse("storefront_edit"),
            {"name": "Sound Pro", "location": "Cebu City", "contact_phone": "invalid-phone!"},
        )
        self.assertEqual(r_bad.status_code, 200)
        self.assertContains(r_bad, "Enter a valid contact number")

        r_ok = self.client.post(
            reverse("storefront_edit"),
            {"name": "Sound Pro", "location": "Cebu City", "contact_phone": "09171234567"},
        )
        self.assertRedirects(r_ok, reverse("storefront_detail", args=[self.owner.pk]))
        self.item.refresh_from_db()
        self.assertIsNotNone(self.item.storefront)

    def test_invalid_status_filter_handled_without_crash(self):
        self.client.force_login(self.customer)
        r_cust = self.client.get(reverse("my_bookings"), {"status": "nonexistent_status"})
        self.assertEqual(r_cust.status_code, 200)
        self.assertContains(r_cust, "Invalid status filter ignored")

        self.client.force_login(self.owner)
        r_own = self.client.get(reverse("owner_bookings"), {"status": "nonexistent_status"})
        self.assertEqual(r_own.status_code, 200)
        self.assertContains(r_own, "Invalid status filter ignored")

