from django.core.exceptions import ValidationError
from django.db import models

from campaigns.models import Campaign
from catalog.models import Product
from workspace.models import BusinessProfile

CONTENT_TYPE_CHOICES = [
    ("social_post", "Social Media Post"),
    ("email", "Email Subject & Body"),
    ("product_description", "Short Product Description"),
    ("announcement", "Promotional Announcement"),
]

TONE_CHOICES = [
    ("friendly", "Friendly & Approachable"),
    ("professional", "Clear & Professional"),
    ("informative", "Helpful & Informative"),
    ("warm", "Warm & Community-Focused"),
    ("urgent", "Time-Sensitive Offer"),
]

GENERATION_SOURCE_CHOICES = [
    ("template", "Built-in Writing Template (No AI)"),
    ("manual", "Written Manually"),
    ("ai_provider", "Optional External AI Provider"),
]


class ContentDraft(models.Model):
    """Editable marketing copy draft scoped to a business workspace."""

    workspace = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="content_drafts",
    )
    campaign = models.ForeignKey(
        Campaign,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="content_drafts",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="content_drafts",
    )
    title = models.CharField(max_length=150)
    content_type = models.CharField(
        max_length=30,
        choices=CONTENT_TYPE_CHOICES,
        default="social_post",
        db_index=True,
    )
    topic = models.CharField(max_length=160)
    audience = models.CharField(max_length=160, blank=True)
    tone = models.CharField(
        max_length=30,
        choices=TONE_CHOICES,
        default="friendly",
    )
    key_benefit = models.CharField(max_length=255, blank=True)
    call_to_action = models.CharField(max_length=120, blank=True)
    keywords = models.CharField(max_length=200, blank=True)
    subject_line = models.CharField(max_length=180, blank=True)
    body = models.TextField()
    generation_source = models.CharField(
        max_length=30,
        choices=GENERATION_SOURCE_CHOICES,
        default="template",
    )
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["workspace", "content_type"]),
            models.Index(fields=["workspace", "is_demo"]),
        ]

    def __str__(self) -> str:
        return self.title

    def clean(self):
        super().clean()
        if self.campaign and self.workspace_id and self.campaign.workspace_id != self.workspace_id:
            raise ValidationError({"campaign": "Selected campaign belongs to another workspace."})
        if self.product and self.workspace_id and self.product.workspace_id != self.workspace_id:
            raise ValidationError({"product": "Selected product belongs to another workspace."})

    def to_plain_text(self) -> str:
        lines = [
            f"Title: {self.title}",
            f"Type: {self.get_content_type_display()}",
            f"Source: {self.get_generation_source_display()}",
            "",
        ]
        if self.subject_line:
            lines.append(f"Subject: {self.subject_line}")
            lines.append("")
        lines.append(self.body)
        lines.extend(
            [
                "",
                "---",
                "Reminder: Verify and review all claims, prices, availability, and legal notices before publishing.",
            ]
        )
        return "\n".join(lines)
