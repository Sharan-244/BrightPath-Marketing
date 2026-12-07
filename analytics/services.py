"""Safe analytics aggregation engine with strict separation between real and demo data."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Sum

from analytics.models import METRIC_SOURCE_CHOICES, CampaignMetric
from campaigns.models import CHANNEL_CHOICES, Campaign
from core.utils import format_money

METRIC_DEFINITIONS = {
    "campaigns": "Total marketing campaigns created in this view (excluding archived).",
    "active_campaigns": "Campaigns currently marked Active.",
    "spend": "Total recorded promotional spend in your workspace currency.",
    "clicks": "Recorded ad, email, or link clicks logged for your campaigns.",
    "visits": "Recorded website or landing-page visits logged for your campaigns.",
    "leads": "Recorded inquiries, form sign-ups, or direct customer leads.",
    "conversions": "Recorded completed sales, bookings, or target outcomes.",
    "conversion_rate": (
        "Recorded conversions divided by recorded visits (or by clicks when visits "
        "are zero). Shown as 'No data yet' when there is no denominator."
    ),
    "ctr": "Click-through rate: recorded clicks divided by recorded impressions.",
    "cost_per_lead": "Recorded spend divided by recorded leads (shown when leads > 0).",
}


def safe_percentage(numerator: int, denominator: int) -> float | None:
    """Compute a percentage safely, returning None when denominator is zero or invalid."""
    if not denominator or denominator <= 0:
        return None
    return round((numerator / denominator) * 100, 2)


def safe_cost_per_unit(spend: Decimal, units: int) -> Decimal | None:
    """Compute Decimal cost per unit safely without division by zero."""
    if not units or units <= 0:
        return None
    return (spend / Decimal(units)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def build_analytics_report(
    workspace,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    campaign_id: int | None = None,
    channel: str = "",
    is_demo_view: bool = False,
) -> dict:
    """
    Aggregate workspace performance metrics efficiently using Django ORM.
    Strictly isolates real metrics (is_demo=False) from sample demo metrics (is_demo=True).
    """
    campaigns_qs = Campaign.objects.filter(
        workspace=workspace,
        is_demo=is_demo_view,
    )
    metrics_qs = CampaignMetric.objects.filter(
        workspace=workspace,
        is_demo=is_demo_view,
    ).select_related("campaign")

    if start_date:
        metrics_qs = metrics_qs.filter(date__gte=start_date)
    if end_date:
        metrics_qs = metrics_qs.filter(date__lte=end_date)
    if campaign_id:
        metrics_qs = metrics_qs.filter(campaign_id=campaign_id)
    if channel:
        metrics_qs = metrics_qs.filter(channel=channel)

    has_metric_rows = metrics_qs.exists()
    agg = metrics_qs.aggregate(
        total_spend=Sum("spend"),
        total_impressions=Sum("impressions"),
        total_clicks=Sum("clicks"),
        total_visits=Sum("visits"),
        total_leads=Sum("leads"),
        total_conversions=Sum("conversions"),
    )

    total_spend = agg["total_spend"] or Decimal("0.00")
    total_impressions = agg["total_impressions"] or 0
    total_clicks = agg["total_clicks"] or 0
    total_visits = agg["total_visits"] or 0
    total_leads = agg["total_leads"] or 0
    total_conversions = agg["total_conversions"] or 0

    conversion_denominator = total_visits if total_visits > 0 else total_clicks
    conversion_basis = "visits" if total_visits > 0 else ("clicks" if total_clicks > 0 else None)
    conversion_rate = safe_percentage(total_conversions, conversion_denominator)
    lead_rate = safe_percentage(total_leads, conversion_denominator)
    ctr = safe_percentage(total_clicks, total_impressions)
    cost_per_lead = safe_cost_per_unit(total_spend, total_leads)

    channel_labels_map = dict(CHANNEL_CHOICES)
    source_labels_map = dict(METRIC_SOURCE_CHOICES)

    channel_rows_raw = (
        metrics_qs.values("channel")
        .annotate(
            spend=Sum("spend"),
            impressions=Sum("impressions"),
            clicks=Sum("clicks"),
            visits=Sum("visits"),
            leads=Sum("leads"),
            conversions=Sum("conversions"),
        )
        .order_by("-leads", "-clicks", "channel")
    )
    channel_breakdown = []
    for row in channel_rows_raw:
        denom = row["visits"] if row["visits"] > 0 else row["clicks"]
        channel_breakdown.append(
            {
                "channel_key": row["channel"],
                "channel_label": channel_labels_map.get(row["channel"], row["channel"]),
                "spend": row["spend"] or Decimal("0.00"),
                "formatted_spend": format_money(row["spend"] or Decimal("0.00"), workspace.currency),
                "impressions": row["impressions"] or 0,
                "clicks": row["clicks"] or 0,
                "visits": row["visits"] or 0,
                "leads": row["leads"] or 0,
                "conversions": row["conversions"] or 0,
                "conversion_rate": safe_percentage(row["conversions"] or 0, denom),
            }
        )

    campaign_rows_raw = (
        metrics_qs.values("campaign_id", "campaign__name", "campaign__channel", "campaign__status")
        .annotate(
            spend=Sum("spend"),
            impressions=Sum("impressions"),
            clicks=Sum("clicks"),
            visits=Sum("visits"),
            leads=Sum("leads"),
            conversions=Sum("conversions"),
        )
        .order_by("-leads", "-clicks", "campaign__name")
    )
    campaign_breakdown = []
    for row in campaign_rows_raw:
        denom = row["visits"] if row["visits"] > 0 else row["clicks"]
        campaign_breakdown.append(
            {
                "campaign_id": row["campaign_id"],
                "campaign_name": row["campaign__name"],
                "channel_label": channel_labels_map.get(row["campaign__channel"], row["campaign__channel"]),
                "status": row["campaign__status"],
                "spend": row["spend"] or Decimal("0.00"),
                "formatted_spend": format_money(row["spend"] or Decimal("0.00"), workspace.currency),
                "impressions": row["impressions"] or 0,
                "clicks": row["clicks"] or 0,
                "visits": row["visits"] or 0,
                "leads": row["leads"] or 0,
                "conversions": row["conversions"] or 0,
                "conversion_rate": safe_percentage(row["conversions"] or 0, denom),
            }
        )

    timeline_raw = (
        metrics_qs.values("date")
        .annotate(
            clicks=Sum("clicks"),
            visits=Sum("visits"),
            leads=Sum("leads"),
            conversions=Sum("conversions"),
            spend=Sum("spend"),
        )
        .order_by("date")
    )
    timeline = list(timeline_raw)

    source_raw = (
        metrics_qs.values("source_type")
        .annotate(
            spend=Sum("spend"),
            clicks=Sum("clicks"),
            visits=Sum("visits"),
            leads=Sum("leads"),
            conversions=Sum("conversions"),
        )
        .order_by("source_type")
    )
    source_breakdown = [
        {
            "source_type": row["source_type"],
            "source_label": source_labels_map.get(row["source_type"], row["source_type"]),
            "spend": format_money(row["spend"] or Decimal("0.00"), workspace.currency),
            "clicks": row["clicks"] or 0,
            "visits": row["visits"] or 0,
            "leads": row["leads"] or 0,
            "conversions": row["conversions"] or 0,
        }
        for row in source_raw
    ]

    chart_payload = {
        "timeline_labels": [row["date"].isoformat() for row in timeline],
        "timeline_clicks": [row["clicks"] or 0 for row in timeline],
        "timeline_visits": [row["visits"] or 0 for row in timeline],
        "timeline_leads": [row["leads"] or 0 for row in timeline],
        "channel_labels": [row["channel_label"] for row in channel_breakdown],
        "channel_clicks": [row["clicks"] for row in channel_breakdown],
        "channel_leads": [row["leads"] for row in channel_breakdown],
    }

    return {
        "is_demo_view": is_demo_view,
        "data_origin_label": (
            "Sample / Demo Data (Preview Only)"
            if is_demo_view
            else "Real Workspace Data (Manual & Imported)"
        ),
        "has_metric_rows": has_metric_rows,
        "campaign_count": campaigns_qs.exclude(status="archived").count(),
        "active_campaigns": campaigns_qs.filter(status="active").count(),
        "total_spend": total_spend,
        "formatted_spend": format_money(total_spend, workspace.currency) if has_metric_rows else "No data yet",
        "total_impressions": total_impressions,
        "total_clicks": total_clicks,
        "total_visits": total_visits,
        "total_leads": total_leads,
        "total_conversions": total_conversions,
        "ctr": ctr,
        "conversion_rate": conversion_rate,
        "conversion_basis": conversion_basis,
        "lead_rate": lead_rate,
        "cost_per_lead": cost_per_lead,
        "formatted_cost_per_lead": (
            format_money(cost_per_lead, workspace.currency) if cost_per_lead is not None else "No data yet"
        ),
        "channel_breakdown": channel_breakdown,
        "campaign_breakdown": campaign_breakdown,
        "source_breakdown": source_breakdown,
        "timeline": timeline,
        "chart_payload": chart_payload,
        "metric_entries": metrics_qs[:50],
        "definitions": METRIC_DEFINITIONS,
    }
