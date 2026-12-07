"""Rule-based improvement suggestions driven strictly by recorded workspace metrics."""
from __future__ import annotations

from decimal import Decimal

from django.urls import reverse

from catalog.models import Product
from customers.models import Contact


def generate_suggestions(
    workspace,
    report: dict,
    *,
    is_demo_view: bool = False,
) -> list[dict]:
    """
    Generate honest, beginner-friendly marketing suggestions solely from
    observed data or observed missing data. Never invents performance outcomes.
    """
    suggestions: list[dict] = []

    product_count = Product.objects.filter(
        workspace=workspace, is_demo=is_demo_view
    ).exclude(status="archived").count()
    contact_qs = Contact.objects.filter(workspace=workspace, is_demo=is_demo_view)
    total_contacts = contact_qs.count()
    subscribed_contacts = contact_qs.filter(consent_status="subscribed").count()

    if product_count == 0:
        suggestions.append(
            {
                "title": "Add your first product or service",
                "trigger": "Triggered by: 0 active products or services in your catalog.",
                "advice": (
                    "Start by listing one main offer with a clear price and description. "
                    "Content Studio can pull those details directly into your promotional drafts."
                ),
                "action_label": "Add product or service",
                "action_url": reverse("catalog:create"),
                "severity": "action",
            }
        )

    if report["campaign_count"] == 0:
        suggestions.append(
            {
                "title": "Plan your first campaign",
                "trigger": "Triggered by: 0 non-archived campaigns in this view.",
                "advice": (
                    "Create a single focused campaign with a start date, channel, and clear "
                    "call-to-action before writing posts or recording results."
                ),
                "action_label": "Create campaign",
                "action_url": reverse("campaigns:create"),
                "severity": "action",
            }
        )
    elif not report["has_metric_rows"]:
        suggestions.append(
            {
                "title": "Collect your first baseline metrics",
                "trigger": (
                    f"Triggered by: {report['campaign_count']} campaign(s) exist, but 0 metric "
                    "entries have been recorded yet."
                ),
                "advice": (
                    "Log your first week of clicks, visits, and inquiries manually or via CSV "
                    "import so you can compare channels honestly instead of guessing."
                ),
                "action_label": "Record metric entry",
                "action_url": reverse("analytics:metric_create"),
                "severity": "action",
            }
        )
    else:
        clicks = report["total_clicks"]
        visits = report["total_visits"]
        leads = report["total_leads"]
        conversions = report["total_conversions"]
        spend = report["total_spend"]

        if clicks >= 20 and visits > 0 and visits < (clicks * 0.5):
            suggestions.append(
                {
                    "title": "Review landing page load time and link destination",
                    "trigger": (
                        f"Triggered by: {clicks} recorded clicks resulted in {visits} visits "
                        "(under 50% click-to-visit rate)."
                    ),
                    "advice": (
                        "When many people click a link but fewer visits are recorded, check that "
                        "your landing-page URL loads quickly on mobile and matches your ad promise."
                    ),
                    "action_label": "Review campaigns",
                    "action_url": reverse("campaigns:list"),
                    "severity": "info",
                }
            )

        if clicks >= 15 and leads == 0:
            suggestions.append(
                {
                    "title": "Make your call-to-action easier to complete",
                    "trigger": (
                        f"Triggered by: {clicks} recorded clicks with 0 recorded leads."
                    ),
                    "advice": (
                        "People are clicking, which shows interest, but no inquiries were logged. "
                        "Try clarifying the next step (like a short contact form or phone number) "
                        "or verify you are recording offline inquiries consistently."
                    ),
                    "action_label": "Refine copy in Content Studio",
                    "action_url": reverse("content_studio:studio"),
                    "severity": "info",
                }
            )

        if spend > Decimal("0.00") and leads == 0 and conversions == 0:
            suggestions.append(
                {
                    "title": "Check whether paid spend is reaching the right audience",
                    "trigger": (
                        f"Triggered by: {report['formatted_spend']} recorded spend with "
                        "0 recorded leads and 0 conversions."
                    ),
                    "advice": (
                        "Before spending more, pause and test one lower-cost message or check "
                        "that leads from this campaign are being logged accurately."
                    ),
                    "action_label": "Inspect analytics breakdown",
                    "action_url": reverse("analytics:report"),
                    "severity": "info",
                }
            )

        channels = report["channel_breakdown"]
        if len(channels) >= 2:
            top = channels[0]
            if top["leads"] > 0:
                suggestions.append(
                    {
                        "title": f"{top['channel_label']} currently leads in recorded inquiries",
                        "trigger": (
                            f"Triggered by: {top['channel_label']} recorded {top['leads']} lead(s), "
                            f"the highest across {len(channels)} tracked channels."
                        ),
                        "advice": (
                            "Consider documenting what message worked well on this channel before "
                            "expanding budget elsewhere. Correlation in small samples does not prove "
                            "causation, so keep logging metrics over several weeks."
                        ),
                        "action_label": "Open channel report",
                        "action_url": reverse("analytics:report"),
                        "severity": "positive",
                    }
                )

    if total_contacts == 0:
        suggestions.append(
            {
                "title": "Organize authorized customer contacts",
                "trigger": "Triggered by: 0 contacts recorded in your workspace.",
                "advice": (
                    "When customers inquire or opt into updates, record their contact details "
                    "and consent status so you know who has opted in and who asked not to be contacted."
                ),
                "action_label": "Add a contact",
                "action_url": reverse("customers:contact_create"),
                "severity": "info",
            }
        )
    elif subscribed_contacts == 0:
        suggestions.append(
            {
                "title": "Confirm opt-in consent before exporting a marketing list",
                "trigger": (
                    f"Triggered by: {total_contacts} contact(s) exist, with 0 marked 'Subscribed'."
                ),
                "advice": (
                    "Only contacts with confirmed 'Subscribed' status appear in marketing CSV "
                    "exports. Review pending contacts and record explicit opt-ins honestly."
                ),
                "action_label": "Review contacts",
                "action_url": reverse("customers:contact_list"),
                "severity": "info",
            }
        )

    if not suggestions:
        suggestions.append(
            {
                "title": "Keep recording consistent weekly snapshots",
                "trigger": (
                    f"Triggered by: {report['total_clicks']} clicks, {report['total_leads']} leads, "
                    "and active workspace records look healthy."
                ),
                "advice": (
                    "Log campaign numbers on a consistent weekly schedule (such as every Monday) "
                    "so month-over-month comparisons stay reliable."
                ),
                "action_label": "Log metric entry",
                "action_url": reverse("analytics:metric_create"),
                "severity": "positive",
            }
        )

    return suggestions
