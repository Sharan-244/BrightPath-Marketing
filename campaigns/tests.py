from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from campaigns.models import Campaign
from workspace.models import BusinessProfile

User = get_user_model()


class CampaignTests(TestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            username="camp_a",
            email="campa@example.com",
            password="StrongPassword!123",
        )
        self.owner_b = User.objects.create_user(
            username="camp_b",
            email="campb@example.com",
            password="StrongPassword!123",
        )
        self.ws_a = BusinessProfile.objects.create(
            owner=self.owner_a,
            name="Workspace A",
            currency="USD",
            onboarding_completed=True,
        )
        self.ws_b = BusinessProfile.objects.create(
            owner=self.owner_b,
            name="Workspace B",
            currency="USD",
            onboarding_completed=True,
        )
        self.campaign_b = Campaign.objects.create(
            workspace=self.ws_b,
            name="Private B Campaign",
            channel="email",
            start_date=date(2026, 5, 1),
        )

    def test_campaign_crud_duplicate_archive_and_search(self):
        self.client.force_login(self.owner_a)

        create_resp = self.client.post(
            reverse("campaigns:create"),
            {
                "name": "Autumn Market Promo",
                "objective": "traffic",
                "channel": "social_media",
                "status": "active",
                "target_audience": "Local weekend shoppers",
                "start_date": "2026-09-01",
                "end_date": "2026-09-30",
                "budget": "150.00",
                "call_to_action": "Visit our booth",
                "landing_page_url": "https://example.com/autumn",
                "notes": "Post every Friday.",
            },
        )
        campaign = Campaign.objects.get(workspace=self.ws_a, name="Autumn Market Promo")
        self.assertRedirects(create_resp, reverse("campaigns:detail", args=[campaign.pk]))

        # Detail page states no auto-publish
        detail = self.client.get(reverse("campaigns:detail", args=[campaign.pk]))
        self.assertContains(detail, "publish automatically")

        # Search & filter
        list_resp = self.client.get(
            reverse("campaigns:list"),
            {"q": "Autumn", "channel": "social_media", "status": "active"},
        )
        self.assertContains(list_resp, "Autumn Market Promo")

        # Duplicate
        dup_resp = self.client.post(reverse("campaigns:duplicate", args=[campaign.pk]))
        copy = Campaign.objects.get(workspace=self.ws_a, name="Copy of Autumn Market Promo")
        self.assertEqual(copy.status, "draft")
        self.assertRedirects(dup_resp, reverse("campaigns:edit", args=[copy.pk]))

        # Archive & delete
        self.client.post(reverse("campaigns:archive_toggle", args=[campaign.pk]))
        campaign.refresh_from_db()
        self.assertEqual(campaign.status, "archived")

        self.client.post(reverse("campaigns:delete", args=[copy.pk]))
        self.assertFalse(Campaign.objects.filter(pk=copy.pk).exists())

    def test_invalid_date_range_and_negative_budget_rejected(self):
        self.client.force_login(self.owner_a)
        resp = self.client.post(
            reverse("campaigns:create"),
            {
                "name": "Broken Dates",
                "objective": "awareness",
                "channel": "website",
                "status": "draft",
                "start_date": "2026-06-15",
                "end_date": "2026-06-01",
                "budget": "-50.00",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "End date cannot be earlier than the start date")
        self.assertContains(resp, "Budget cannot be negative")
        self.assertFalse(Campaign.objects.filter(workspace=self.ws_a).exists())

    def test_cross_workspace_campaign_isolation(self):
        self.client.force_login(self.owner_a)
        self.assertEqual(
            self.client.get(reverse("campaigns:detail", args=[self.campaign_b.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("campaigns:duplicate", args=[self.campaign_b.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("campaigns:delete", args=[self.campaign_b.pk])).status_code,
            404,
        )
        self.assertTrue(Campaign.objects.filter(pk=self.campaign_b.pk).exists())

    def test_csrf_enforced_on_campaign_duplicate(self):
        own_campaign = Campaign.objects.create(
            workspace=self.ws_a,
            name="Own Camp",
            start_date=date(2026, 5, 1),
            budget=Decimal("50.00"),
        )
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner_a)
        resp = csrf_client.post(reverse("campaigns:duplicate", args=[own_campaign.pk]))
        self.assertEqual(resp.status_code, 403)
