from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from campaigns.models import CHANNEL_CHOICES, Campaign
from workspace.models import BusinessProfile

METRIC_SOURCE_CHOICES = [
    ("manual", "Manually Entered"),
    ("imported", "Imported CSV"),
    ("demo", "Sample / Demo Data"),
]


class CampaignMetric(models.Model):
    """
    Recorded performance metrics for a workspace campaign.
    Explicitly distinguishes manual entries, CSV imports, and sample demo data.
    """

    workspace = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="metrics",
    )
    campaign = models.ForeignKey(
        Campaign,
        on_delete=models.CASCADE,
        related_name="metrics",
    )
    date = models.DateField(db_index=True)
    channel = models.CharField(
        max_length=20,
        choices=CHANNEL_CHOICES,
        db_index=True,
    )
    source_type = models.CharField(
        max_length=20,
        choices=METRIC_SOURCE_CHOICES,
        default="manual",
        db_index=True,
    )
    spend = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    impressions = models.PositiveIntegerField(default=0)
    clicks = models.PositiveIntegerField(default=0)
    visits = models.PositiveIntegerField(default=0)
    leads = models.PositiveIntegerField(default=0)
    conversions = models.PositiveIntegerField(default=0)
    notes = models.CharField(max_length=255, blank=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        indexes = [
            models.Index(fields=["workspace", "is_demo", "date"]),
            models.Index(fields=["workspace", "channel", "is_demo"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(spend__gte=Decimal("0.00")),
                name="analytics_metric_spend_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.campaign.name} ({self.date})"

    def clean(self):
        super().clean()
        if self.spend is not None and self.spend < Decimal("0.00"):
            raise ValidationError({"spend": "Spend cannot be negative."})
        if self.campaign_id and self.workspace_id and self.campaign.workspace_id != self.workspace_id:
            raise ValidationError({"campaign": "Selected campaign belongs to another workspace."})

    def save(self, *args, **kwargs):
        if not self.channel and self.campaign_id:
            self.channel = self.campaign.channel
        if self.source_type == "demo":
            self.is_demo = True
        elif self.is_demo:
            self.source_type = "demo"
        super().save(*args, **kwargs)
