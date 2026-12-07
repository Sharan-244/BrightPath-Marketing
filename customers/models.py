from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from workspace.models import BusinessProfile

CONTACT_SOURCE_CHOICES = [
    ("direct_inquiry", "Direct customer inquiry"),
    ("website_form", "Website sign-up form"),
    ("in_store", "In-store / point of sale"),
    ("referral", "Customer referral"),
    ("event", "Workshop or local event"),
    ("manual_import", "Authorized list entry"),
]

CONSENT_STATUS_CHOICES = [
    ("subscribed", "Subscribed (Marketing permitted)"),
    ("pending", "Pending confirmation"),
    ("unsubscribed", "Unsubscribed (Opted out)"),
    ("suppressed", "Suppressed (Do not contact)"),
]

SEGMENT_CONSENT_FILTERS = [
    ("subscribed_only", "Subscribed only (Recommended for outreach)"),
    ("all_non_suppressed", "Subscribed or Pending (excludes unsubscribed/suppressed)"),
    ("any", "Any consent status (summary view only)"),
]


class Contact(models.Model):
    """
    Authorized customer or lead contact belonging to a business workspace.
    Collects only essential communication fields and explicit consent status.
    """

    workspace = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="contacts",
    )
    name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True, db_index=True)
    phone = models.CharField(max_length=32, blank=True, db_index=True)
    source = models.CharField(
        max_length=40,
        choices=CONTACT_SOURCE_CHOICES,
        default="direct_inquiry",
        db_index=True,
    )
    tags = models.CharField(
        max_length=255,
        blank=True,
        help_text="Comma-separated tags, e.g. newsletter, repeat-buyer",
    )
    consent_status = models.CharField(
        max_length=20,
        choices=CONSENT_STATUS_CHOICES,
        default="pending",
        db_index=True,
    )
    consent_updated_at = models.DateTimeField(null=True, blank=True)
    authorized_collection_confirmed = models.BooleanField(default=True)
    last_activity_date = models.DateField(null=True, blank=True, db_index=True)
    notes = models.TextField(blank=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["workspace", "consent_status"]),
            models.Index(fields=["workspace", "source"]),
            models.Index(fields=["workspace", "is_demo"]),
        ]

    def __str__(self) -> str:
        return self.name or self.email or self.phone or f"Contact #{self.pk}"

    @property
    def display_label(self) -> str:
        return self.name or self.email or self.phone or "Unnamed Contact"

    @property
    def is_marketable(self) -> bool:
        return self.consent_status == "subscribed"

    @property
    def is_suppressed_or_opted_out(self) -> bool:
        return self.consent_status in {"unsubscribed", "suppressed"}

    @property
    def tag_list(self) -> list[str]:
        return [t.strip() for t in self.tags.split(",") if t.strip()]

    def clean(self):
        super().clean()
        self.email = (self.email or "").strip().lower()
        self.phone = (self.phone or "").strip()
        if not self.email and not self.phone:
            raise ValidationError(
                "Please provide at least an email address or a phone number."
            )
        if self.tags:
            normalized = []
            seen = set()
            for raw in self.tags.split(","):
                tag = raw.strip().lower()
                if tag and tag not in seen:
                    normalized.append(tag)
                    seen.add(tag)
            self.tags = ", ".join(normalized)


class AudienceSegment(models.Model):
    """
    Transparent, rule-based audience segment using consent, source, tags,
    and activity dates without inferring sensitive traits.
    """

    workspace = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="segments",
    )
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    consent_filter = models.CharField(
        max_length=24,
        choices=SEGMENT_CONSENT_FILTERS,
        default="subscribed_only",
    )
    source_filter = models.CharField(
        max_length=40,
        choices=[("", "Any source"), *CONTACT_SOURCE_CHOICES],
        blank=True,
    )
    tag_filter = models.CharField(max_length=80, blank=True)
    active_within_days = models.PositiveIntegerField(null=True, blank=True)
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["workspace", "is_demo"]),
        ]

    def __str__(self) -> str:
        return self.name

    def get_matching_contacts(self):
        """Evaluate transparent segment rules strictly within the workspace."""
        qs = Contact.objects.filter(workspace=self.workspace, is_demo=self.is_demo)

        if self.consent_filter == "subscribed_only":
            qs = qs.filter(consent_status="subscribed")
        elif self.consent_filter == "all_non_suppressed":
            qs = qs.filter(consent_status__in=["subscribed", "pending"])

        if self.source_filter:
            qs = qs.filter(source=self.source_filter)

        if self.tag_filter:
            qs = qs.filter(tags__icontains=self.tag_filter.strip().lower())

        if self.active_within_days:
            cutoff_date = timezone.localdate() - timedelta(days=self.active_within_days)
            qs = qs.filter(
                Q(last_activity_date__gte=cutoff_date)
                | Q(last_activity_date__isnull=True, created_at__date__gte=cutoff_date)
            )

        return qs

    def rule_summary(self) -> list[str]:
        rules = [f"Consent: {self.get_consent_filter_display()}"]
        if self.source_filter:
            rules.append(f"Source: {self.get_source_filter_display()}")
        if self.tag_filter:
            rules.append(f"Tag includes: '{self.tag_filter.strip().lower()}'")
        if self.active_within_days:
            rules.append(f"Activity within last {self.active_within_days} days")
        rules.append("Scope: Sample demo records only" if self.is_demo else "Scope: Real workspace contacts")
        return rules
