from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from analytics.models import CampaignMetric
from analytics.services import build_analytics_report
from analytics.suggestions import generate_suggestions
from campaigns.models import Campaign
from workspace.models import BusinessProfile

User = get_user_model()


class AnalyticsTests(TestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            username="ana_a",
            email="anaa@example.com",
            password="StrongPassword!123",
        )
        self.owner_b = User.objects.create_user(
            username="ana_b",
            email="anab@example.com",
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
        self.camp_a = Campaign.objects.create(
            workspace=self.ws_a,
            name="Spring Launch",
            channel="social_media",
            status="active",
            start_date=date(2026, 4, 1),
        )
        self.camp_b = Campaign.objects.create(
            workspace=self.ws_b,
            name="Workspace B Camp",
            channel="email",
            status="active",
            start_date=date(2026, 4, 1),
        )

    def test_empty_dataset_and_zero_division_safety(self):
        report = build_analytics_report(self.ws_a)
        self.assertFalse(report["has_metric_rows"])
        self.assertEqual(report["formatted_spend"], "No data yet")
        self.assertIsNone(report["ctr"])
        self.assertIsNone(report["conversion_rate"])
        self.assertIsNone(report["cost_per_lead"])

        # Zero denominators in recorded rows must not raise ZeroDivisionError
        CampaignMetric.objects.create(
            workspace=self.ws_a,
            campaign=self.camp_a,
            date=date(2026, 4, 2),
            channel="social_media",
            source_type="manual",
            spend=Decimal("40.00"),
            impressions=0,
            clicks=0,
            visits=0,
            leads=0,
            conversions=0,
        )
        report_zero = build_analytics_report(self.ws_a)
        self.assertTrue(report_zero["has_metric_rows"])
        self.assertEqual(report_zero["total_spend"], Decimal("40.00"))
        self.assertIsNone(report_zero["ctr"])
        self.assertIsNone(report_zero["conversion_rate"])
        self.assertIsNone(report_zero["cost_per_lead"])

    def test_calculations_date_filtering_and_suggestions(self):
        CampaignMetric.objects.create(
            workspace=self.ws_a,
            campaign=self.camp_a,
            date=date(2026, 4, 5),
            channel="social_media",
            source_type="manual",
            spend=Decimal("50.00"),
            impressions=1000,
            clicks=50,
            visits=40,
            leads=5,
            conversions=2,
        )
        CampaignMetric.objects.create(
            workspace=self.ws_a,
            campaign=self.camp_a,
            date=date(2026, 5, 5),
            channel="social_media",
            source_type="imported",
            spend=Decimal("50.00"),
            impressions=1000,
            clicks=50,
            visits=60,
            leads=5,
            conversions=3,
        )

        all_report = build_analytics_report(self.ws_a)
        self.assertEqual(all_report["total_spend"], Decimal("100.00"))
        self.assertEqual(all_report["total_clicks"], 100)
        self.assertEqual(all_report["total_visits"], 100)
        self.assertEqual(all_report["total_leads"], 10)
        self.assertEqual(all_report["total_conversions"], 5)
        self.assertEqual(all_report["ctr"], 5.0)
        self.assertEqual(all_report["conversion_rate"], 5.0)
        self.assertEqual(all_report["cost_per_lead"], Decimal("10.00"))

        april_report = build_analytics_report(
            self.ws_a,
            start_date=date(2026, 4, 1),
            end_date=date(2026, 4, 30),
        )
        self.assertEqual(april_report["total_spend"], Decimal("50.00"))
        self.assertEqual(april_report["total_conversions"], 2)

        tips = generate_suggestions(self.ws_a, all_report)
        self.assertTrue(len(tips) >= 1)
        self.assertTrue(all("Triggered by:" in t["trigger"] for t in tips))

    def test_csv_import_and_report_export_and_isolation(self):
        self.client.force_login(self.owner_a)

        csv_bytes = (
            b"campaign_name,date,channel,spend,impressions,clicks,visits,leads,conversions\n"
            b"Spring Launch,2026-04-10,social_media,30.00,600,30,24,4,1\n"
        )
        import_resp = self.client.post(
            reverse("analytics:metric_import"),
            {"csv_file": SimpleUploadedFile("metrics.csv", csv_bytes, content_type="text/csv")},
        )
        self.assertRedirects(import_resp, reverse("analytics:report"))
        metric = CampaignMetric.objects.get(workspace=self.ws_a)
        self.assertEqual(metric.source_type, "imported")
        self.assertFalse(metric.is_demo)

        # Negative spend in CSV rejected
        bad_csv = (
            b"campaign_name,date,channel,spend,impressions,clicks,visits,leads,conversions\n"
            b"Spring Launch,2026-04-11,social_media,-5.00,10,1,1,0,0\n"
        )
        bad_resp = self.client.post(
            reverse("analytics:metric_import"),
            {"csv_file": SimpleUploadedFile("bad.csv", bad_csv, content_type="text/csv")},
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertContains(bad_resp, "zero or positive numbers")

        # Export CSV
        export_resp = self.client.get(reverse("analytics:export_csv"))
        self.assertEqual(export_resp.status_code, 200)
        self.assertIn("Imported CSV", export_resp.content.decode("utf-8"))

        # Isolation: cannot delete workspace B metric
        metric_b = CampaignMetric.objects.create(
            workspace=self.ws_b,
            campaign=self.camp_b,
            date=date(2026, 4, 1),
            channel="email",
            spend=Decimal("15.00"),
        )
        self.assertEqual(
            self.client.post(reverse("analytics:metric_delete", args=[metric_b.pk])).status_code,
            404,
        )
