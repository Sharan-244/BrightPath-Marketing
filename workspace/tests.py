import json
import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from campaigns.models import Campaign
from catalog.models import Product
from workspace.models import BusinessProfile

User = get_user_model()
TEMP_MEDIA_DIR = tempfile.mkdtemp(prefix="bp_ws_test_media_")


def _make_png_bytes() -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (24, 24), color=(15, 92, 92))
    img.save(buf, format="PNG")
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_DIR)
class WorkspaceIsolationAndSettingsTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_DIR, ignore_errors=True)
        super().tearDownClass()
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="StrongPassword!123",
        )
        self.user_b = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="StrongPassword!123",
        )
        self.ws_a = BusinessProfile.objects.create(
            owner=self.user_a,
            name="Alice Books",
            currency="USD",
            timezone="America/New_York",
            onboarding_completed=True,
        )
        self.ws_b = BusinessProfile.objects.create(
            owner=self.user_b,
            name="Bob Coffee",
            currency="EUR",
            timezone="Europe/Berlin",
            onboarding_completed=True,
        )

    def test_incomplete_onboarding_redirects_user_to_onboarding(self):
        new_user = User.objects.create_user(
            username="carol",
            email="carol@example.com",
            password="StrongPassword!123",
        )
        self.client.force_login(new_user)
        resp = self.client.get(reverse("core:dashboard"))
        self.assertRedirects(resp, reverse("workspace:onboarding"))

        submit = self.client.post(
            reverse("workspace:onboarding"),
            {
                "name": "Carol Florals",
                "business_type": "retail",
                "location": "Seattle, WA",
                "currency": "USD",
                "primary_goal": "local_foot_traffic",
                "load_sample_data": True,
            },
        )
        self.assertRedirects(submit, reverse("core:dashboard"))
        profile = BusinessProfile.objects.get(owner=new_user)
        self.assertTrue(profile.onboarding_completed)
        self.assertTrue(profile.demo_mode_enabled)
        self.assertTrue(profile.campaigns.filter(is_demo=True).exists())

    def test_logo_upload_validation_and_uuid_filename(self):
        self.client.force_login(self.user_a)
        valid_logo = SimpleUploadedFile(
            "my-secret-logo.png",
            _make_png_bytes(),
            content_type="image/png",
        )
        resp = self.client.post(
            reverse("workspace:settings"),
            {
                "name": "Alice Books",
                "business_type": "retail",
                "category": "Books",
                "description": "Independent bookshop",
                "website": "https://alicebooks.example.com",
                "contact_email": "hello@alicebooks.example.com",
                "location": "Boston",
                "currency": "USD",
                "timezone": "America/New_York",
                "primary_goal": "brand_awareness",
                "logo": valid_logo,
            },
        )
        self.assertRedirects(resp, reverse("workspace:settings"))
        self.ws_a.refresh_from_db()
        self.assertTrue(bool(self.ws_a.logo.name))
        self.assertNotIn("my-secret-logo", self.ws_a.logo.name)

    def test_logo_rejects_disallowed_file_type_and_oversized_file(self):
        self.client.force_login(self.user_a)
        bad_file = SimpleUploadedFile(
            "payload.svg",
            b"<svg onload='alert(1)'></svg>",
            content_type="image/svg+xml",
        )
        resp = self.client.post(
            reverse("workspace:settings"),
            {
                "name": "Alice Books",
                "business_type": "retail",
                "currency": "USD",
                "timezone": "UTC",
                "primary_goal": "brand_awareness",
                "logo": bad_file,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Unsupported image file type")

        oversized = SimpleUploadedFile(
            "huge.png",
            b"0" * (2 * 1024 * 1024 + 50),
            content_type="image/png",
        )
        resp2 = self.client.post(
            reverse("workspace:settings"),
            {
                "name": "Alice Books",
                "business_type": "retail",
                "currency": "USD",
                "timezone": "UTC",
                "primary_goal": "brand_awareness",
                "logo": oversized,
            },
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertContains(resp2, "too large")

    def test_workspace_json_export_isolates_other_workspace_records(self):
        Product.objects.create(
            workspace=self.ws_a,
            name="Alice Novel",
            price="18.00",
            currency="USD",
        )
        Product.objects.create(
            workspace=self.ws_b,
            name="Bob Espresso",
            price="4.50",
            currency="EUR",
        )
        Campaign.objects.create(
            workspace=self.ws_b,
            name="Bob Secret Campaign",
            start_date="2026-05-01",
        )

        self.client.force_login(self.user_a)
        resp = self.client.get(reverse("workspace:export_json"))
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content.decode("utf-8"))
        self.assertEqual(data["workspace"]["name"], "Alice Books")
        self.assertEqual([p["name"] for p in data["products"]], ["Alice Novel"])
        self.assertEqual(data["campaigns"], [])

    def test_csrf_enforced_on_demo_load_and_clear(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user_a)
        resp = csrf_client.post(reverse("workspace:demo_load"))
        self.assertEqual(resp.status_code, 403)
