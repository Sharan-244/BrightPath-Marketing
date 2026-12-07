from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from campaigns.models import Campaign
from catalog.models import Product
from content_studio.models import ContentDraft
from workspace.models import BusinessProfile

User = get_user_model()


class ContentStudioTests(TestCase):
    def setUp(self):
        self.owner_a = User.objects.create_user(
            username="studio_a",
            email="studioa@example.com",
            password="StrongPassword!123",
        )
        self.owner_b = User.objects.create_user(
            username="studio_b",
            email="studiob@example.com",
            password="StrongPassword!123",
        )
        self.ws_a = BusinessProfile.objects.create(
            owner=self.owner_a,
            name="Oak Bakery",
            currency="USD",
            onboarding_completed=True,
        )
        self.ws_b = BusinessProfile.objects.create(
            owner=self.owner_b,
            name="Pine Studio",
            currency="USD",
            onboarding_completed=True,
        )
        self.product_a = Product.objects.create(
            workspace=self.ws_a,
            name="Sourdough Loaf",
            price="8.50",
            currency="USD",
        )
        self.campaign_b = Campaign.objects.create(
            workspace=self.ws_b,
            name="Other User Campaign",
            start_date=date(2026, 6, 1),
        )
        self.draft_b = ContentDraft.objects.create(
            workspace=self.ws_b,
            title="Secret B Draft",
            content_type="social_post",
            topic="Private",
            body="Private content",
        )

    def test_generate_template_draft_save_edit_and_export_without_ai_key(self):
        self.client.force_login(self.owner_a)

        # Generate template draft locally
        gen_resp = self.client.post(
            reverse("content_studio:studio"),
            {
                "studio_action": "generate_template",
                "content_type": "email",
                "tone": "friendly",
                "product": self.product_a.pk,
                "topic": "Weekend Sourdough Pre-Orders",
                "audience": "Neighborhood regulars",
                "key_benefit": "Baked fresh each morning",
                "call_to_action": "Order by Friday noon",
                "keywords": "bakery, sourdough",
            },
        )
        self.assertEqual(gen_resp.status_code, 200)
        self.assertContains(gen_resp, "Built-in Writing Template (No AI API used)")
        self.assertContains(gen_resp, "Weekend Sourdough Pre-Orders")

        # Save draft
        save_resp = self.client.post(
            reverse("content_studio:studio"),
            {
                "studio_action": "save",
                "generation_source_value": "template",
                "title": "Sourdough Email Draft",
                "content_type": "email",
                "tone": "friendly",
                "product": self.product_a.pk,
                "topic": "Weekend Sourdough Pre-Orders",
                "audience": "Neighborhood regulars",
                "key_benefit": "Baked fresh each morning",
                "call_to_action": "Order by Friday noon",
                "keywords": "bakery, sourdough",
                "subject_line": "Fresh Sourdough Pre-Orders",
                "body": "Reserve your fresh sourdough loaf by Friday noon.",
            },
        )
        draft = ContentDraft.objects.get(workspace=self.ws_a, title="Sourdough Email Draft")
        self.assertRedirects(save_resp, reverse("content_studio:draft_edit", args=[draft.pk]))
        self.assertEqual(draft.generation_source, "template")

        # Edit draft
        edit_resp = self.client.post(
            reverse("content_studio:draft_edit", args=[draft.pk]),
            {
                "title": "Sourdough Email Draft v2",
                "content_type": "email",
                "tone": "friendly",
                "product": self.product_a.pk,
                "topic": "Weekend Sourdough Pre-Orders",
                "audience": "Neighborhood regulars",
                "key_benefit": "Baked fresh each morning",
                "call_to_action": "Order by Friday noon",
                "keywords": "bakery, sourdough",
                "subject_line": "Fresh Sourdough Pre-Orders Open",
                "body": "Updated draft body text.",
            },
        )
        self.assertRedirects(edit_resp, reverse("content_studio:draft_edit", args=[draft.pk]))
        draft.refresh_from_db()
        self.assertEqual(draft.title, "Sourdough Email Draft v2")

        # Export plain text
        export_resp = self.client.get(reverse("content_studio:draft_export", args=[draft.pk]))
        self.assertEqual(export_resp.status_code, 200)
        self.assertEqual(export_resp["Content-Type"], "text/plain; charset=utf-8")
        body_text = export_resp.content.decode("utf-8")
        self.assertIn("Sourdough Email Draft v2", body_text)
        self.assertIn("Updated draft body text.", body_text)
        self.assertIn("Verify", body_text.title())

    def test_cross_workspace_draft_isolation_and_foreign_fk_rejected(self):
        self.client.force_login(self.owner_a)
        self.assertEqual(
            self.client.get(reverse("content_studio:draft_edit", args=[self.draft_b.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("content_studio:draft_export", args=[self.draft_b.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("content_studio:draft_delete", args=[self.draft_b.pk])).status_code,
            404,
        )

        # Crafted POST referencing workspace B campaign must be rejected
        crafted = self.client.post(
            reverse("content_studio:studio"),
            {
                "studio_action": "save",
                "title": "IDOR Attempt",
                "content_type": "social_post",
                "tone": "friendly",
                "campaign": self.campaign_b.pk,
                "topic": "Test",
                "body": "Body",
            },
        )
        self.assertEqual(crafted.status_code, 200)
        self.assertFalse(ContentDraft.objects.filter(workspace=self.ws_a).exists())
