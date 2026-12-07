from datetime import date
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from analytics.models import CampaignMetric
from analytics.services import build_analytics_report
from campaigns.models import Campaign
from catalog.models import Product
from content_studio.models import ContentDraft
from core.demo import clear_demo_for_workspace, seed_demo_for_workspace
from customers.models import AudienceSegment, Contact
from workspace.models import BusinessProfile

User = get_user_model()


class CoreDemoIsolationAndAccessibilityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="core_owner",
            email="core@example.com",
            password="StrongPassword!123",
        )
        self.workspace = BusinessProfile.objects.create(
            owner=self.user,
            name="Bright Goods Co",
            business_type="retail",
            currency="USD",
            timezone="America/Chicago",
            onboarding_completed=True,
        )

    def test_demo_data_is_isolated_from_real_metrics_and_clearing_preserves_real_data(self):
        # Seed sample demo records
        seed_demo_for_workspace(self.workspace)
        self.assertTrue(CampaignMetric.objects.filter(workspace=self.workspace, is_demo=True).exists())

        # Create real campaign + real metric
        real_camp = Campaign.objects.create(
            workspace=self.workspace,
            name="Real Spring Sale",
            channel="website",
            status="active",
            start_date=date(2026, 4, 1),
            is_demo=False,
        )
        CampaignMetric.objects.create(
            workspace=self.workspace,
            campaign=real_camp,
            date=date(2026, 4, 3),
            channel="website",
            source_type="manual",
            spend=Decimal("100.00"),
            clicks=10,
            visits=8,
            leads=2,
            conversions=1,
            is_demo=False,
        )

        # Real report MUST NOT include demo numbers
        real_report = build_analytics_report(self.workspace, is_demo_view=False)
        self.assertEqual(real_report["total_spend"], Decimal("100.00"))
        self.assertEqual(real_report["total_clicks"], 10)
        self.assertEqual(real_report["total_leads"], 2)
        self.assertEqual(real_report["campaign_count"], 1)

        # Demo report MUST NOT include real numbers
        demo_report = build_analytics_report(self.workspace, is_demo_view=True)
        self.assertNotEqual(demo_report["total_spend"], Decimal("100.00"))
        self.assertEqual(demo_report["total_spend"], Decimal("82.00"))
        self.assertEqual(demo_report["total_clicks"], 183)
        self.assertEqual(demo_report["data_origin_label"], "Sample / Demo Data (Preview Only)")

        # Dashboard real view shows $100.00 and Real Workspace Data badge
        self.client.force_login(self.user)
        dash_real = self.client.get(reverse("core:dashboard"))
        self.assertContains(dash_real, "Real Workspace Data")
        self.assertContains(dash_real, "$100.00")

        # Dashboard demo preview shows Sample / Demo Data Only and $82.00
        dash_demo = self.client.get(reverse("core:dashboard"), {"mode": "demo"})
        self.assertContains(dash_demo, "Sample / Demo Data Only")
        self.assertContains(dash_demo, "$82.00")

        # Clearing demo preserves real records
        clear_demo_for_workspace(self.workspace)
        self.assertFalse(CampaignMetric.objects.filter(workspace=self.workspace, is_demo=True).exists())
        self.assertTrue(Campaign.objects.filter(pk=real_camp.pk).exists())
        self.assertTrue(CampaignMetric.objects.filter(workspace=self.workspace, is_demo=False).exists())

    def test_seed_demo_management_command_is_idempotent(self):
        out1 = StringIO()
        call_command("seed_demo", "--username", "cli_demo", "--password", "DemoPass!1234", stdout=out1)
        ws = BusinessProfile.objects.get(owner__username="cli_demo")
        count_first = ws.campaigns.filter(is_demo=True).count()
        self.assertGreater(count_first, 0)

        out2 = StringIO()
        call_command("seed_demo", "--username", "cli_demo", stdout=out2)
        self.assertEqual(ws.campaigns.filter(is_demo=True).count(), count_first)
        self.assertIn("no duplicates", out2.getvalue())

    def test_all_key_pages_render_without_error_and_have_accessibility_basics(self):
        product = Product.objects.create(
            workspace=self.workspace,
            name="Gift Box",
            price=Decimal("25.00"),
            currency="USD",
        )
        campaign = Campaign.objects.create(
            workspace=self.workspace,
            name="Local Launch",
            start_date=date(2026, 4, 1),
        )
        draft = ContentDraft.objects.create(
            workspace=self.workspace,
            title="Launch Post",
            topic="Launch",
            body="Visit us this week!",
        )
        contact = Contact.objects.create(
            workspace=self.workspace,
            name="Sam",
            email="sam@example.com",
            consent_status="subscribed",
        )
        segment = AudienceSegment.objects.create(
            workspace=self.workspace,
            name="Subscribed",
        )
        metric = CampaignMetric.objects.create(
            workspace=self.workspace,
            campaign=campaign,
            date=date(2026, 4, 2),
            channel="social_media",
            spend=Decimal("15.00"),
            clicks=12,
            visits=10,
            leads=2,
            conversions=1,
        )

        # Public pages
        for url in [
            reverse("core:home"),
            reverse("core:help"),
            reverse("accounts:login"),
            reverse("accounts:signup"),
            reverse("accounts:password_reset"),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Public page failed: {url}")
            html = resp.content.decode("utf-8")
            self.assertIn('<html lang="en">', html)
            self.assertIn("Skip to main content", html)
            self.assertIn("<h1", html)

        # Authenticated pages
        self.client.force_login(self.user)
        auth_urls = [
            reverse("core:dashboard"),
            reverse("core:help"),
            reverse("workspace:settings"),
            reverse("accounts:settings"),
            reverse("accounts:password_change"),
            reverse("catalog:list"),
            reverse("catalog:create"),
            reverse("catalog:detail", args=[product.pk]),
            reverse("catalog:edit", args=[product.pk]),
            reverse("catalog:delete", args=[product.pk]),
            reverse("campaigns:list"),
            reverse("campaigns:create"),
            reverse("campaigns:detail", args=[campaign.pk]),
            reverse("campaigns:edit", args=[campaign.pk]),
            reverse("campaigns:delete", args=[campaign.pk]),
            reverse("content_studio:studio"),
            reverse("content_studio:draft_list"),
            reverse("content_studio:draft_edit", args=[draft.pk]),
            reverse("content_studio:draft_delete", args=[draft.pk]),
            reverse("customers:contact_list"),
            reverse("customers:contact_create"),
            reverse("customers:contact_detail", args=[contact.pk]),
            reverse("customers:contact_edit", args=[contact.pk]),
            reverse("customers:contact_delete", args=[contact.pk]),
            reverse("customers:segment_list"),
            reverse("customers:segment_create"),
            reverse("customers:segment_detail", args=[segment.pk]),
            reverse("customers:segment_edit", args=[segment.pk]),
            reverse("customers:segment_delete", args=[segment.pk]),
            reverse("analytics:report"),
            reverse("analytics:metric_create"),
            reverse("analytics:metric_import"),
            reverse("analytics:metric_delete", args=[metric.pk]),
        ]
        for url in auth_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Auth page failed: {url}")
            html = resp.content.decode("utf-8")
            self.assertIn('<main id="main-content"', html)
            self.assertIn('aria-label="Primary navigation"', html)
            self.assertIn("<h1", html)

        # Verify accessible form labels and analytics chart accessible alternatives
        studio_html = self.client.get(reverse("content_studio:studio")).content.decode("utf-8")
        self.assertIn('for="id_topic"', studio_html)
        self.assertIn('for="id_body"', studio_html)

        analytics_html = self.client.get(reverse("analytics:report")).content.decode("utf-8")
        self.assertIn('role="img"', analytics_html)
        self.assertIn("View accessible daily data table", analytics_html)
        self.assertIn('aria-label="Explain conversion rate calculation"', analytics_html)

        # Verify custom 404 renders cleanly
        not_found = self.client.get("/this-route-does-not-exist/")
        self.assertEqual(not_found.status_code, 404)
        self.assertContains(not_found, "404 — Page Not Found", status_code=404)
