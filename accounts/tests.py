from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from workspace.models import BusinessProfile

User = get_user_model()


class AccountsAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username="owner_one",
            email="owner1@example.com",
            password="StrongPassword!123",
        )

    def test_signup_creates_user_and_redirects_to_onboarding(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "new_baker",
                "email": "baker@example.com",
                "first_name": "Sam",
                "last_name": "Lee",
                "password1": "BakeryPass!9876",
                "password2": "BakeryPass!9876",
            },
        )
        self.assertRedirects(response, reverse("workspace:onboarding"))
        created = User.objects.get(username="new_baker")
        self.assertEqual(created.email, "baker@example.com")
        self.assertNotEqual(created.password, "BakeryPass!9876")

    def test_signup_rejects_duplicate_email(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "other_user",
                "email": "OWNER1@example.com",
                "password1": "BakeryPass!9876",
                "password2": "BakeryPass!9876",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")

    def test_login_logout_and_post_only_logout(self):
        BusinessProfile.objects.create(
            owner=self.user,
            name="Owner One Studio",
            onboarding_completed=True,
        )
        login_resp = self.client.post(
            reverse("accounts:login"),
            {"username": "owner_one", "password": "StrongPassword!123"},
        )
        self.assertRedirects(login_resp, reverse("core:dashboard"))

        get_logout = self.client.get(reverse("accounts:logout"))
        self.assertEqual(get_logout.status_code, 405)

        post_logout = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(post_logout, reverse("core:home"))

    def test_login_throttling_blocks_after_repeated_failures(self):
        for _ in range(5):
            resp = self.client.post(
                reverse("accounts:login"),
                {"username": "owner_one", "password": "WrongPassword!"},
            )
            self.assertEqual(resp.status_code, 200)

        blocked = self.client.post(
            reverse("accounts:login"),
            {"username": "owner_one", "password": "WrongPassword!"},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "Too many sign-in attempts", status_code=429)

    def test_auth_required_pages_redirect_anonymous_users(self):
        protected_urls = [
            reverse("core:dashboard"),
            reverse("workspace:onboarding"),
            reverse("workspace:settings"),
            reverse("catalog:list"),
            reverse("campaigns:list"),
            reverse("content_studio:studio"),
            reverse("customers:contact_list"),
            reverse("customers:segment_list"),
            reverse("analytics:report"),
            reverse("accounts:settings"),
        ]
        for url in protected_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f"Expected redirect for {url}")
            self.assertIn(reverse("accounts:login"), resp["Location"])

    def test_password_reset_flow_sends_email_and_resets_password(self):
        resp = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "owner1@example.com"},
        )
        self.assertRedirects(resp, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)

    def test_csrf_enforced_on_login_and_logout(self):
        csrf_client = Client(enforce_csrf_checks=True)
        resp = csrf_client.post(
            reverse("accounts:login"),
            {"username": "owner_one", "password": "StrongPassword!123"},
        )
        self.assertEqual(resp.status_code, 403)
