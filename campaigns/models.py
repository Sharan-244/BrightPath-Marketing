from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q

from core.utils import format_money
from core.validators import validate_safe_http_url
from workspace.models import BusinessProfile

CHANNEL_CHOICES = [
    ("social_media", "Social Media"),
    ("email", "Email"),
    ("website", "Website"),
    ("search", "Search"),
    ("offline", "Offline / Print / Local"),
]

CAMPAIGN_STATUS_CHOICES = [
    ("draft", "Draft"),
    ("scheduled", "Scheduled"),
    ("active", "Active"),
    ("paused", "Paused"),
    ("completed", "Completed"),
    ("archived", "Archived"),
]

OBJECTIVE_CHOICES = [
    ("awareness", "Build brand awareness"),
    ("traffic", "Drive website visits"),
    ("leads", "Collect customer inquiries / leads"),
    ("sales", "Promote specific product or service sales"),
    ("retention", "Reconnect with existing customers"),
    ("local_visits", "Encourage in-person store or event visits"),
]


class Campaign(models.Model):
    """A planned or tracked marketing campaign belonging to a business workspace."""

    workspace = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="campaigns",
    )
    name = models.CharField(max_length=140)
    objective = models.CharField(
        max_length=40,
        choices=OBJECTIVE_CHOICES,
        default="awareness",
    )
    channel = models.CharField(
        max_length=20,
        choices=CHANNEL_CHOICES,
        default="social_media",
        db_index=True,
    )
    target_audience = models.CharField(max_length=200, blank=True)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(blank=True, null=True, db_index=True)
    budget = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(
        max_length=20,
        choices=CAMPAIGN_STATUS_CHOICES,
        default="draft",
        db_index=True,
    )
    call_to_action = models.CharField(max_length=120, blank=True)
    landing_page_url = models.URLField(max_length=300, blank=True)
    notes = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date", "-updated_at"]
        indexes = [
            models.Index(fields=["workspace", "status"]),
            models.Index(fields=["workspace", "channel"]),
            models.Index(fields=["workspace", "is_demo"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(budget__isnull=True) | Q(budget__gte=Decimal("0.00")),
                name="campaigns_campaign_budget_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gte=F("start_date")),
                name="campaigns_campaign_end_after_start",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def formatted_budget(self) -> str:
        if self.budget is None:
            return "No budget set"
        return format_money(self.budget, self.workspace.currency)

    def clean(self):
        super().clean()
        if self.budget is not None and self.budget < Decimal("0.00"):
            raise ValidationError({"budget": "Budget cannot be negative."})
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError(
                {"end_date": "End date cannot be earlier than the start date."}
            )
        if self.landing_page_url:
            self.landing_page_url = validate_safe_http_url(self.landing_page_url)
