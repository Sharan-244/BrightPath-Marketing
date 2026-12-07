from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from analytics.models import CampaignMetric
from analytics.services import build_analytics_report
from analytics.suggestions import generate_suggestions
from campaigns.models import Campaign
from catalog.models import Product
from content_studio.models import ContentDraft
from core.mixins import workspace_required
from customers.models import Contact


def home_view(request):
    """Public landing page introducing BrightPath and linking to sign-in/sign-up."""
    if request.user.is_authenticated:
        workspace = getattr(request, "workspace", None)
        if workspace and workspace.onboarding_completed:
            return redirect("core:dashboard")
        return redirect("workspace:onboarding")
    return render(request, "core/home.html")


@workspace_required
def dashboard_view(request):
    """Main small-business dashboard with honest metrics, quick actions, and suggestions."""
    workspace = request.workspace
    requested_mode = request.GET.get("mode", "").strip()

    has_demo_records = (
        Campaign.objects.filter(workspace=workspace, is_demo=True).exists()
        or CampaignMetric.objects.filter(workspace=workspace, is_demo=True).exists()
    )
    is_demo_view = requested_mode == "demo" and has_demo_records

    report = build_analytics_report(workspace, is_demo_view=is_demo_view)
    suggestions = generate_suggestions(workspace, report, is_demo_view=is_demo_view)

    recent_campaigns = Campaign.objects.filter(
        workspace=workspace, is_demo=is_demo_view
    ).order_by("-updated_at")[:5]
    recent_drafts = ContentDraft.objects.filter(
        workspace=workspace, is_demo=is_demo_view
    ).order_by("-updated_at")[:4]

    counts = {
        "products": Product.objects.filter(
            workspace=workspace, is_demo=is_demo_view
        ).exclude(status="archived").count(),
        "campaigns": report["campaign_count"],
        "active_campaigns": report["active_campaigns"],
        "contacts": Contact.objects.filter(
            workspace=workspace, is_demo=is_demo_view
        ).count(),
        "subscribed_contacts": Contact.objects.filter(
            workspace=workspace, is_demo=is_demo_view, consent_status="subscribed"
        ).count(),
        "drafts": ContentDraft.objects.filter(
            workspace=workspace, is_demo=is_demo_view
        ).count(),
    }

    return render(
        request,
        "core/dashboard.html",
        {
            "workspace": workspace,
            "report": report,
            "suggestions": suggestions,
            "recent_campaigns": recent_campaigns,
            "recent_drafts": recent_drafts,
            "counts": counts,
            "has_demo_records": has_demo_records,
            "is_demo_view": is_demo_view,
        },
    )


def help_privacy_view(request):
    """Beginner-friendly platform guide plus draft privacy/terms notices for review."""
    return render(request, "core/help_privacy.html")


def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    return render(request, "errors/500.html", status=500)
