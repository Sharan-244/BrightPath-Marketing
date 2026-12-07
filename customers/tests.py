from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from customers.models import AudienceSegment, Contact
from workspace.models import BusinessProfile

User = get_user_model()


class CustomersAndConsentTests(TestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            username="cust_a",
            email="custa@example.com",
            password="StrongPassword!123",
        )
        self.owner_b = User.objects.create_user(
            username="cust_b",
            email="custb@example.com",
            password="StrongPassword!123",
        )
        self.ws_a = BusinessProfile.objects.create(
            owner=self.owner_a,
            name="Workspace A",
            onboarding_completed=True,
        )
        self.ws_b = BusinessProfile.objects.create(
            owner=self.owner_b,
            name="Workspace B",
            onboarding_completed=True,
        )
        self.contact_b = Contact.objects.create(
            workspace=self.ws_b,
            name="Bob Contact",
            email="bobclient@example.com",
            consent_status="subscribed",
        )
        self.segment_b = AudienceSegment.objects.create(
            workspace=self.ws_b,
            name="Bob Segment",
        )

    def test_contact_requires_email_or_phone(self):
        self.client.force_login(self.owner_a)
        resp = self.client.post(
            reverse("customers:contact_create"),
            {
                "name": "No Contact Info",
                "email": "",
                "phone": "",
                "source": "direct_inquiry",
                "consent_status": "pending",
                "authorized_collection_confirmed": True,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "at least an email address or a phone number")
        self.assertFalse(Contact.objects.filter(workspace=self.ws_a).exists())

    def test_consent_suppression_and_safe_csv_export(self):
        Contact.objects.create(
            workspace=self.ws_a,
            name="=CMD('calc') Subscribed User",
            email="subscribed@example.com",
            source="website_form",
            tags="newsletter, vip",
            consent_status="subscribed",
        )
        Contact.objects.create(
            workspace=self.ws_a,
            name="Pending User",
            email="pending@example.com",
            consent_status="pending",
        )
        Contact.objects.create(
            workspace=self.ws_a,
            name="Unsubscribed User",
            email="unsub@example.com",
            consent_status="unsubscribed",
        )
        Contact.objects.create(
            workspace=self.ws_a,
            name="Suppressed User",
            email="suppressed@example.com",
            consent_status="suppressed",
        )
        Contact.objects.create(
            workspace=self.ws_a,
            name="Demo Subscribed User",
            email="demo@example.invalid",
            consent_status="subscribed",
            is_demo=True,
        )

        self.client.force_login(self.owner_a)
        export_resp = self.client.get(reverse("customers:contact_export"))
        self.assertEqual(export_resp.status_code, 200)
        csv_text = export_resp.content.decode("utf-8")

        # Only subscribed real contacts exported, and formula injection neutralized
        self.assertIn("subscribed@example.com", csv_text)
        self.assertIn("'=CMD('calc') Subscribed User", csv_text)
        self.assertNotIn("pending@example.com", csv_text)
        self.assertNotIn("unsub@example.com", csv_text)
        self.assertNotIn("suppressed@example.com", csv_text)
        self.assertNotIn("demo@example.invalid", csv_text)
        self.assertNotIn("bobclient@example.com", csv_text)

    def test_consent_toggle_updates_status_and_requires_csrf(self):
        contact = Contact.objects.create(
            workspace=self.ws_a,
            name="Taylor",
            email="taylor@example.com",
            consent_status="subscribed",
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner_a)
        blocked = csrf_client.post(
            reverse("customers:contact_consent", args=[contact.pk]),
            {"consent_status": "suppressed"},
        )
        self.assertEqual(blocked.status_code, 403)

        self.client.force_login(self.owner_a)
        resp = self.client.post(
            reverse("customers:contact_consent", args=[contact.pk]),
            {"consent_status": "suppressed"},
        )
        self.assertRedirects(resp, reverse("customers:contact_detail", args=[contact.pk]))
        contact.refresh_from_db()
        self.assertEqual(contact.consent_status, "suppressed")
        self.assertIsNotNone(contact.consent_updated_at)

    def test_audience_segment_transparent_rules_and_isolation(self):
        today = timezone.localdate()
        c_match = Contact.objects.create(
            workspace=self.ws_a,
            name="Match",
            email="match@example.com",
            source="website_form",
            tags="newsletter, local",
            consent_status="subscribed",
            last_activity_date=today - timedelta(days=5),
        )
        Contact.objects.create(
            workspace=self.ws_a,
            name="Opted Out",
            email="out@example.com",
            source="website_form",
            tags="newsletter",
            consent_status="unsubscribed",
            last_activity_date=today - timedelta(days=2),
        )
        Contact.objects.create(
            workspace=self.ws_a,
            name="Old Activity",
            email="old@example.com",
            source="website_form",
            tags="newsletter",
            consent_status="subscribed",
            last_activity_date=today - timedelta(days=90),
        )

        seg = AudienceSegment.objects.create(
            workspace=self.ws_a,
            name="Recent Newsletter Readers",
            consent_filter="subscribed_only",
            source_filter="website_form",
            tag_filter="newsletter",
            active_within_days=30,
        )
        matches = list(seg.get_matching_contacts())
        self.assertEqual(matches, [c_match])

        self.client.force_login(self.owner_a)
        self.assertEqual(
            self.client.get(reverse("customers:contact_detail", args=[self.contact_b.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("customers:segment_detail", args=[self.segment_b.pk])).status_code,
            404,
        )
