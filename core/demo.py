"""Idempotent sample demo data generator clearly separated from real workspace records."""
from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from analytics.models import CampaignMetric
from campaigns.models import Campaign
from catalog.models import Product
from content_studio.models import ContentDraft
from core.utils import record_audit_log
from customers.models import AudienceSegment, Contact


@transaction.atomic
def seed_demo_for_workspace(workspace) -> bool:
    """
    Create clearly labelled sample/demo records for a workspace.
    Safe to run multiple times without duplicating demo records.
    Returns True if new demo records were created, False if already present.
    """
    if (
        workspace.products.filter(is_demo=True).exists()
        or workspace.campaigns.filter(is_demo=True).exists()
    ):
        workspace.demo_mode_enabled = True
        workspace.save(update_fields=["demo_mode_enabled", "updated_at"])
        return False

    today = timezone.localdate()

    p1 = Product.objects.create(
        workspace=workspace,
        name="[Sample] Seasonal Tasting Box",
        category="Featured Bundles",
        price=Decimal("34.00"),
        currency=workspace.currency,
        description="Sample catalog item showing how to highlight a seasonal offer with clear pricing.",
        status="active",
        is_demo=True,
    )
    p2 = Product.objects.create(
        workspace=workspace,
        name="[Sample] 1-Hour Starter Consultation",
        category="Services",
        price=Decimal("85.00"),
        currency=workspace.currency,
        description="Sample service item demonstrating how service-based businesses describe bookings.",
        status="active",
        is_demo=True,
    )

    c1 = Campaign.objects.create(
        workspace=workspace,
        name="[Sample] Neighborhood Welcome Campaign",
        objective="awareness",
        channel="social_media",
        target_audience="Local residents within 10 km",
        start_date=today - timedelta(days=14),
        end_date=today + timedelta(days=16),
        budget=Decimal("120.00"),
        status="active",
        call_to_action="Stop by this weekend or reserve online",
        notes="Sample campaign record for exploring campaign organization.",
        is_demo=True,
    )
    c2 = Campaign.objects.create(
        workspace=workspace,
        name="[Sample] Monthly Customer Newsletter",
        objective="retention",
        channel="email",
        target_audience="Subscribed returning customers",
        start_date=today - timedelta(days=21),
        end_date=today + timedelta(days=9),
        budget=Decimal("25.00"),
        status="active",
        call_to_action="Reply to book your preferred slot",
        notes="Sample email campaign demonstrating multi-channel tracking.",
        is_demo=True,
    )

    ContentDraft.objects.create(
        workspace=workspace,
        campaign=c1,
        product=p1,
        title="[Sample] Weekend Social Announcement",
        content_type="social_post",
        topic="Seasonal Tasting Box Release",
        audience="Neighborhood customers",
        tone="friendly",
        key_benefit="Prepared fresh with straightforward local pickup.",
        call_to_action="Visit us this Saturday or reserve yours ahead of time.",
        keywords="local, weekend, seasonal",
        body=(
            f"Good news from {workspace.name}: [Sample] Seasonal Tasting Box!\n\n"
            "Prepared fresh with straightforward local pickup.\n\n"
            "Visit us this Saturday or reserve yours ahead of time."
        ),
        generation_source="template",
        is_demo=True,
    )
    ContentDraft.objects.create(
        workspace=workspace,
        campaign=c2,
        product=p2,
        title="[Sample] Monthly Customer Email",
        content_type="email",
        topic="Book Your Seasonal Check-In",
        audience="Subscribed repeat customers",
        tone="warm",
        key_benefit="Save time with personalized guidance tailored to your goals.",
        call_to_action="Reply to this email to pick a convenient time.",
        subject_line="[Sample] Monthly update & open booking times",
        body=(
            "Hi there (subscribed customer),\n\n"
            f"From our team at {workspace.name}: we opened new consultation times this month.\n\n"
            "Next step: Reply to this email to pick a convenient time."
        ),
        generation_source="template",
        is_demo=True,
    )

    Contact.objects.create(
        workspace=workspace,
        name="[Sample] Alex Morgan",
        email="alex.sample@example.invalid",
        source="website_form",
        tags="newsletter, local",
        consent_status="subscribed",
        consent_updated_at=timezone.now() - timedelta(days=10),
        authorized_collection_confirmed=True,
        last_activity_date=today - timedelta(days=5),
        notes="Sample subscribed contact for demonstration only.",
        is_demo=True,
    )
    Contact.objects.create(
        workspace=workspace,
        name="[Sample] Priya Nair",
        email="priya.sample@example.invalid",
        source="in_store",
        tags="repeat-buyer, newsletter",
        consent_status="subscribed",
        consent_updated_at=timezone.now() - timedelta(days=7),
        authorized_collection_confirmed=True,
        last_activity_date=today - timedelta(days=3),
        notes="Sample repeat customer contact.",
        is_demo=True,
    )
    Contact.objects.create(
        workspace=workspace,
        name="[Sample] Sam Taylor",
        phone="+1-555-0109",
        source="direct_inquiry",
        tags="inquiry",
        consent_status="pending",
        consent_updated_at=timezone.now() - timedelta(days=2),
        authorized_collection_confirmed=True,
        last_activity_date=today - timedelta(days=2),
        notes="Sample pending contact awaiting opt-in confirmation.",
        is_demo=True,
    )
    Contact.objects.create(
        workspace=workspace,
        name="[Sample] Jamie Lee",
        email="jamie.optedout@example.invalid",
        source="event",
        tags="event-2026",
        consent_status="unsubscribed",
        consent_updated_at=timezone.now() - timedelta(days=4),
        authorized_collection_confirmed=True,
        last_activity_date=today - timedelta(days=12),
        notes="Sample unsubscribed contact (automatically excluded from marketing exports).",
        is_demo=True,
    )

    AudienceSegment.objects.create(
        workspace=workspace,
        name="[Sample] Newsletter Subscribers",
        description="Sample segment matching subscribed contacts tagged 'newsletter'.",
        consent_filter="subscribed_only",
        tag_filter="newsletter",
        is_demo=True,
    )

    sample_days = [
        (c1, "social_media", 12, Decimal("28.00"), 640, 38, 29, 4, 2),
        (c1, "social_media", 6, Decimal("32.00"), 790, 52, 41, 6, 3),
        (c2, "email", 9, Decimal("10.00"), 210, 44, 39, 7, 4),
        (c2, "email", 3, Decimal("12.00"), 230, 49, 43, 8, 5),
    ]
    for camp, ch, days_ago, spend, impr, clicks, visits, leads, conv in sample_days:
        CampaignMetric.objects.create(
            workspace=workspace,
            campaign=camp,
            date=today - timedelta(days=days_ago),
            channel=ch,
            source_type="demo",
            spend=spend,
            impressions=impr,
            clicks=clicks,
            visits=visits,
            leads=leads,
            conversions=conv,
            notes="Sample demo metric entry (kept separate from real workspace data).",
            is_demo=True,
        )

    workspace.demo_mode_enabled = True
    workspace.save(update_fields=["demo_mode_enabled", "updated_at"])
    record_audit_log(
        workspace,
        workspace.owner,
        "demo.seeded",
        "Loaded clearly labelled sample demo records.",
        target_type="BusinessProfile",
        target_id=workspace.pk,
    )
    return True


@transaction.atomic
def clear_demo_for_workspace(workspace) -> int:
    """Delete all sample demo records for a workspace without touching real records."""
    deleted_count = 0
    for qs in (
        workspace.metrics.filter(is_demo=True),
        workspace.content_drafts.filter(is_demo=True),
        workspace.segments.filter(is_demo=True),
        workspace.contacts.filter(is_demo=True),
        workspace.campaigns.filter(is_demo=True),
        workspace.products.filter(is_demo=True),
    ):
        count, _ = qs.delete()
        deleted_count += count

    workspace.demo_mode_enabled = False
    workspace.save(update_fields=["demo_mode_enabled", "updated_at"])
    record_audit_log(
        workspace,
        workspace.owner,
        "demo.cleared",
        f"Cleared {deleted_count} sample demo record(s).",
        target_type="BusinessProfile",
        target_id=workspace.pk,
    )
    return deleted_count
