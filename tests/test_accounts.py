"""Sequence diagram 1: Log In, plus registration, profile and role-based access."""
from django.urls import reverse

from accounts.models import AccountStatus, Role, User

from .base import BaseTestCase


class RegistrationTests(BaseTestCase):
    def test_register_creates_hashed_user_and_logs_in(self):
        resp = self.client.post(reverse("accounts:register"), {
            "full_name": "Nadia Islam", "email": "Nadia@Example.com", "phone": "01812-345678",
            "password1": "Bazar#Price2026", "password2": "Bazar#Price2026",
        })
        self.assertRedirects(resp, reverse("dashboard:user"))
        u = User.objects.get(email="nadia@example.com")
        self.assertEqual(u.role, Role.USER)
        self.assertEqual(u.phone, "01812345678")
        self.assertNotEqual(u.password, "Bazar#Price2026")
        self.assertTrue(u.check_password("Bazar#Price2026"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), u.pk)

    def test_duplicate_email_rejected(self):
        resp = self.client.post(reverse("accounts:register"), {
            "full_name": "Copy", "email": "USER@test.bd", "phone": "01712345678",
            "password1": "Bazar#Price2026", "password2": "Bazar#Price2026",
        })
        self.assertContains(resp, "already exists")
        self.assertEqual(User.objects.filter(email__iexact="user@test.bd").count(), 1)

    def test_password_mismatch_and_bad_phone(self):
        resp = self.client.post(reverse("accounts:register"), {
            "full_name": "Someone", "email": "x@y.bd", "phone": "12345",
            "password1": "Bazar#Price2026", "password2": "Different#2026",
        })
        self.assertContains(resp, "don&#x27;t match")
        self.assertContains(resp, "Bangladeshi mobile number")
        self.assertFalse(User.objects.filter(email="x@y.bd").exists())


    def test_phone_is_required(self):
        resp = self.client.post(reverse("accounts:register"), {
            "full_name": "No Phone", "email": "np@y.bd", "phone": "",
            "password1": "Bazar#Price2026", "password2": "Bazar#Price2026",
        })
        self.assertContains(resp, "Enter your phone number.")
        self.assertContains(resp, "is-invalid")
        self.assertFalse(User.objects.filter(email="np@y.bd").exists())


class LoginTests(BaseTestCase):
    """login(email, password) -> verifyInfo() -> alt ACTIVE / BLOCKED-INACTIVE / invalid."""

    def post_login(self, email, pw):
        return self.client.post(reverse("accounts:login"), {"email": email, "password": pw, "remember": "on"})

    def test_each_role_redirected_to_own_dashboard(self):
        for user, pw, target in [(self.user, "User@12345", "dashboard:user"), (self.staff, "Staff@12345", "staff:dashboard"),
                                 (self.admin, "Admin@12345", "manage:dashboard")]:
            self.client.logout()
            resp = self.post_login(user.email, pw)
            self.assertRedirects(resp, reverse(target), msg_prefix=user.email)

    def test_invalid_credentials_show_error(self):
        resp = self.post_login("user@test.bd", "wrong-password")
        self.assertContains(resp, "don&#x27;t match an account")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_blocked_and_inactive_accounts_cannot_log_in(self):
        resp = self.post_login("blocked@test.bd", "User@12345")
        self.assertContains(resp, "Your account is blocked")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.user3.account_status = AccountStatus.INACTIVE
        self.user3.save()
        resp = self.post_login("user3@test.bd", "User@12345")
        self.assertContains(resp, "Your account is inactive")

    def test_user_blocked_after_login_is_signed_out(self):
        self.login(self.user2)
        User.objects.filter(pk=self.user2.pk).update(account_status=AccountStatus.BLOCKED)
        resp = self.client.get(reverse("products:list"))
        self.assertRedirects(resp, reverse("accounts:login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.client.post(reverse("accounts:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)


class AccessControlTests(BaseTestCase):
    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("products:list"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])

    def test_user_cannot_open_staff_or_admin_pages(self):
        self.login(self.user)
        for name in ["staff:dashboard", "staff:pending", "staff:collect", "manage:dashboard", "manage:users", "manage:complaints"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)

    def test_staff_can_open_staff_pages_but_not_admin(self):
        self.login(self.staff)
        self.assertEqual(self.client.get(reverse("staff:pending")).status_code, 200)
        self.assertEqual(self.client.get(reverse("manage:dashboard")).status_code, 403)

    def test_admin_can_open_everything(self):
        self.login(self.admin)
        for name in ["staff:dashboard", "staff:pending", "manage:dashboard", "manage:users", "manage:generate"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_profile_update(self):
        self.login(self.user)
        resp = self.client.post(reverse("accounts:profile"), {"save_profile": "1", "p-full_name": "Rakib H.", "p-phone": "01911222333"})
        self.assertRedirects(resp, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.full_name, "Rakib H.")
        self.assertEqual(self.user.phone, "01911222333")
