import shutil
import tempfile
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from catalog.models import Product
from workspace.models import BusinessProfile

User = get_user_model()
TEMP_MEDIA_DIR = tempfile.mkdtemp(prefix="bp_cat_test_media_")


def _valid_jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (32, 32), color=(20, 110, 90)).save(buf, format="JPEG")
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA_DIR)
class CatalogTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TEMP_MEDIA_DIR, ignore_errors=True)
        super().tearDownClass()
    def setUp(self):
        self.owner_a = User.objects.create_user(
            username="cat_a",
            email="cata@example.com",
            password="StrongPassword!123",
        )
        self.owner_b = User.objects.create_user(
            username="cat_b",
            email="catb@example.com",
            password="StrongPassword!123",
        )
        self.ws_a = BusinessProfile.objects.create(
            owner=self.owner_a,
            name="Studio A",
            currency="USD",
            onboarding_completed=True,
        )
        self.ws_b = BusinessProfile.objects.create(
            owner=self.owner_b,
            name="Studio B",
            currency="USD",
            onboarding_completed=True,
        )
        self.product_b = Product.objects.create(
            workspace=self.ws_b,
            name="Bob Private Service",
            price=Decimal("99.00"),
            currency="USD",
        )

    def test_product_crud_and_archive_toggle(self):
        self.client.force_login(self.owner_a)

        # Create
        create_resp = self.client.post(
            reverse("catalog:create"),
            {
                "name": "Artisan Candle",
                "category": "Home",
                "price": "24.50",
                "currency": "USD",
                "status": "active",
                "product_url": "https://studioa.example.com/candle",
                "description": "Soy wax candle.",
                "image": SimpleUploadedFile(
                    "evil_name.jpg", _valid_jpeg_bytes(), content_type="image/jpeg"
                ),
            },
        )
        product = Product.objects.get(workspace=self.ws_a, name="Artisan Candle")
        self.assertRedirects(create_resp, reverse("catalog:detail", args=[product.pk]))
        self.assertNotIn("evil_name", product.image.name)

        # Edit
        edit_resp = self.client.post(
            reverse("catalog:edit", args=[product.pk]),
            {
                "name": "Artisan Cedar Candle",
                "category": "Home",
                "price": "29.00",
                "currency": "USD",
                "status": "active",
                "product_url": "https://studioa.example.com/candle",
                "description": "Updated scent.",
            },
        )
        self.assertRedirects(edit_resp, reverse("catalog:detail", args=[product.pk]))
        product.refresh_from_db()
        self.assertEqual(product.name, "Artisan Cedar Candle")
        self.assertEqual(product.price, Decimal("29.00"))

        # Archive & restore
        self.client.post(reverse("catalog:archive_toggle", args=[product.pk]))
        product.refresh_from_db()
        self.assertEqual(product.status, "archived")
        self.client.post(reverse("catalog:archive_toggle", args=[product.pk]))
        product.refresh_from_db()
        self.assertEqual(product.status, "active")

        # Delete
        del_page = self.client.get(reverse("catalog:delete", args=[product.pk]))
        self.assertEqual(del_page.status_code, 200)
        del_resp = self.client.post(reverse("catalog:delete", args=[product.pk]))
        self.assertRedirects(del_resp, reverse("catalog:list"))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())

    def test_negative_price_and_unsafe_url_and_spoofed_image_rejected(self):
        self.client.force_login(self.owner_a)
        resp = self.client.post(
            reverse("catalog:create"),
            {
                "name": "Invalid Item",
                "price": "-10.00",
                "currency": "USD",
                "status": "active",
                "product_url": "javascript:alert(1)",
                "image": SimpleUploadedFile(
                    "fake.png", b"<html>not an image</html>", content_type="image/png"
                ),
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Price cannot be negative")
        self.assertContains(resp, "Enter a valid URL")
        self.assertContains(resp, "not an image or a corrupted image")
        self.assertFalse(Product.objects.filter(workspace=self.ws_a).exists())

    def test_cross_workspace_product_idor_blocked(self):
        self.client.force_login(self.owner_a)
        for url in [
            reverse("catalog:detail", args=[self.product_b.pk]),
            reverse("catalog:edit", args=[self.product_b.pk]),
            reverse("catalog:delete", args=[self.product_b.pk]),
        ]:
            self.assertEqual(self.client.get(url).status_code, 404)

        self.assertEqual(
            self.client.post(reverse("catalog:archive_toggle", args=[self.product_b.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("catalog:delete", args=[self.product_b.pk])).status_code,
            404,
        )
        self.assertTrue(Product.objects.filter(pk=self.product_b.pk).exists())

    def test_csrf_enforced_on_product_create(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner_a)
        resp = csrf_client.post(
            reverse("catalog:create"),
            {"name": "Blocked", "price": "10.00", "currency": "USD", "status": "active"},
        )
        self.assertEqual(resp.status_code, 403)
