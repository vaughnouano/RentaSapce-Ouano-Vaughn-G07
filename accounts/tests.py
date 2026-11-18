from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import User

PW = "Str0ng-Pass-123"


def mk(username, role, **kw):
    return User.objects.create_user(username=username, email=f"{username}@x.test", password=PW, role=role, **kw)


class AccountTests(TestCase):
    def reg_data(self, **over):
        d = dict(username="newbie", first_name="N", last_name="B", email="newbie@x.test", phone="",
                 role="customer", password1=PW, password2=PW)
        d.update(over)
        return d

    def test_register_customer_hashes_password(self):
        r = self.client.post(reverse("register"), self.reg_data())
        self.assertRedirects(r, reverse("login"))
        u = User.objects.get(username="newbie")
        self.assertNotEqual(u.password, PW)
        self.assertTrue(u.password.startswith("pbkdf2_"))
        self.assertEqual(u.role, "customer")

    def test_register_validation(self):
        mk("dup", "customer")
        self.assertContains(self.client.post(reverse("register"), self.reg_data(email="DUP@x.test")), "already exists")
        self.assertContains(self.client.post(reverse("register"), self.reg_data(password2="nope")), "didn")
        self.assertContains(self.client.post(reverse("register"), self.reg_data(email="bad")), "valid email")
        self.assertContains(self.client.post(reverse("register"), self.reg_data(first_name="")), "required")

    def test_cannot_self_register_as_admin(self):
        r = self.client.post(reverse("register"), self.reg_data(role="admin"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="newbie").exists())

    def test_owner_requires_documents_and_is_pending(self):
        r = self.client.post(reverse("register"), self.reg_data(role="owner", business_name="B"))
        self.assertContains(r, "valid ID is required")
        doc = lambda n: SimpleUploadedFile(n, b"%PDF-1.4 x", content_type="application/pdf")
        r = self.client.post(reverse("register"), self.reg_data(role="owner", business_name="B", valid_id=doc("id.pdf"), proof_of_ownership=doc("p.pdf")))
        self.assertRedirects(r, reverse("login"))
        self.assertEqual(User.objects.get(username="newbie").verification_status, "pending")

    def test_login_logout_and_invalid(self):
        mk("c1", "customer")
        r = self.client.post(reverse("login"), {"username": "c1", "password": "wrong"})
        self.assertContains(r, "Invalid username/email or password")
        r = self.client.post(reverse("login"), {"username": "c1@x.test", "password": PW})
        self.assertRedirects(r, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.post(reverse("logout")).status_code, 302)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_required(self):
        for name in ("dashboard", "dashboard_admin", "dashboard_owner", "dashboard_customer", "profile", "profile_edit"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn(reverse("login"), r.url)

    def test_role_routing_and_isolation(self):
        users = {"admin": mk("a", "admin"), "owner": mk("o", "owner"), "customer": mk("c", "customer")}
        for role, u in users.items():
            self.client.force_login(u)
            self.assertRedirects(self.client.get(reverse("dashboard")), reverse(f"dashboard_{role}"))
            for other in users:
                resp = self.client.get(reverse(f"dashboard_{other}"))
                self.assertEqual(resp.status_code, 200 if other == role else 403, (role, other))

    def test_profile_update_only_own(self):
        a, b = mk("a1", "customer"), mk("b1", "customer")
        self.client.force_login(a)
        self.assertContains(self.client.get(reverse("profile")), "a1@x.test")
        r = self.client.post(reverse("profile_edit"), {"first_name": "Z", "last_name": "Y", "email": "a1@x.test", "phone": "09171234567"})
        self.assertRedirects(r, reverse("profile"))
        a.refresh_from_db(); b.refresh_from_db()
        self.assertEqual(a.first_name, "Z"); self.assertEqual(b.first_name, "")
        self.assertContains(self.client.post(reverse("profile_edit"), {"first_name": "Z", "last_name": "Y", "email": "b1@x.test"}), "already uses")

    def test_admin_approves_owner_only_admin(self):
        o = mk("o2", "owner", verification_status="pending", business_name="Biz")
        self.client.force_login(mk("c2", "customer"))
        self.assertEqual(self.client.post(reverse("verify_owner", args=[o.pk, "approve"])).status_code, 403)
        self.client.force_login(mk("ad", "admin"))
        self.client.post(reverse("verify_owner", args=[o.pk, "approve"]))
        o.refresh_from_db(); self.assertEqual(o.verification_status, "approved")
