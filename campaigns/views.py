from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from campaigns.forms import CampaignForm
from campaigns.models import CAMPAIGN_STATUS_CHOICES, CHANNEL_CHOICES, Campaign
from core.mixins import workspace_required
from core.utils import record_audit_log


@workspace_required
def campaign_list(request):
    """Search, filter, sort, and paginate campaigns in the user's workspace."""
    workspace = request.workspace
    queryset = Campaign.objects.filter(workspace=workspace)

    q = request.GET.get("q", "").strip()
    channel = request.GET.get("channel", "").strip()
    status = request.GET.get("status", "").strip()
    sort = request.GET.get("sort", "newest").strip()

    if q:
        queryset = queryset.filter(
            Q(name__icontains=q)
            | Q(target_audience__icontains=q)
            | Q(notes__icontains=q)
        )
    valid_channels = {choice[0] for choice in CHANNEL_CHOICES}
    if channel in valid_channels:
        queryset = queryset.filter(channel=channel)

    valid_statuses = {choice[0] for choice in CAMPAIGN_STATUS_CHOICES}
    if status in valid_statuses:
        queryset = queryset.filter(status=status)

    sort_map = {
        "newest": ("-created_at",),
        "start_desc": ("-start_date", "-created_at"),
        "start_asc": ("start_date", "name"),
        "budget_desc": ("-budget", "-created_at"),
        "name_asc": ("name",),
    }
    queryset = queryset.order_by(*sort_map.get(sort, ("-created_at",)))

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "campaigns/campaign_list.html",
        {
            "page_obj": page_obj,
            "campaigns": page_obj.object_list,
            "q": q,
            "channel": channel,
            "status": status,
            "sort": sort,
            "channel_choices": CHANNEL_CHOICES,
            "status_choices": CAMPAIGN_STATUS_CHOICES,
            "total_count": Campaign.objects.filter(workspace=workspace).count(),
        },
    )


@workspace_required
def campaign_create(request):
    """Create a new planned or tracked campaign."""
    workspace = request.workspace
    if request.method == "POST":
        form = CampaignForm(request.POST)
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.workspace = workspace
            campaign.is_demo = False
            campaign.save()
            record_audit_log(
                workspace,
                request.user,
                "campaign.created",
                f"Created campaign '{campaign.name}'.",
                target_type="Campaign",
                target_id=campaign.pk,
            )
            messages.success(request, f"Campaign '{campaign.name}' created.")
            return redirect("campaigns:detail", pk=campaign.pk)
    else:
        form = CampaignForm()

    return render(
        request,
        "campaigns/campaign_form.html",
        {"form": form, "is_edit": False},
    )


@workspace_required
def campaign_detail(request, pk):
    """Display campaign details, linked content drafts, and recorded metrics."""
    campaign = get_object_or_404(Campaign, pk=pk, workspace=request.workspace)
    related_drafts = (
        campaign.content_drafts.filter(workspace=request.workspace)
        .select_related("product")
        .order_by("-updated_at")[:10]
    )
    metrics_qs = campaign.metrics.filter(workspace=request.workspace).order_by("-date", "-created_at")
    totals = metrics_qs.aggregate(
        total_spend=Sum("spend"),
        total_impressions=Sum("impressions"),
        total_clicks=Sum("clicks"),
        total_visits=Sum("visits"),
        total_leads=Sum("leads"),
        total_conversions=Sum("conversions"),
    )
    metric_summary = {
        "has_metrics": metrics_qs.exists(),
        "total_spend": totals["total_spend"] or Decimal("0.00"),
        "total_impressions": totals["total_impressions"] or 0,
        "total_clicks": totals["total_clicks"] or 0,
        "total_visits": totals["total_visits"] or 0,
        "total_leads": totals["total_leads"] or 0,
        "total_conversions": totals["total_conversions"] or 0,
    }

    return render(
        request,
        "campaigns/campaign_detail.html",
        {
            "campaign": campaign,
            "related_drafts": related_drafts,
            "recent_metrics": metrics_qs[:15],
            "metric_summary": metric_summary,
        },
    )


@workspace_required
def campaign_update(request, pk):
    """Edit an existing campaign in the user's workspace."""
    campaign = get_object_or_404(Campaign, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        form = CampaignForm(request.POST, instance=campaign)
        if form.is_valid():
            campaign = form.save()
            record_audit_log(
                request.workspace,
                request.user,
                "campaign.updated",
                f"Updated campaign '{campaign.name}'.",
                target_type="Campaign",
                target_id=campaign.pk,
            )
            messages.success(request, f"Campaign '{campaign.name}' updated.")
            return redirect("campaigns:detail", pk=campaign.pk)
    else:
        form = CampaignForm(instance=campaign)

    return render(
        request,
        "campaigns/campaign_form.html",
        {"form": form, "campaign": campaign, "is_edit": True},
    )


@workspace_required
@require_POST
def campaign_duplicate(request, pk):
    """Duplicate a campaign safely as a fresh draft inside the workspace."""
    source = get_object_or_404(Campaign, pk=pk, workspace=request.workspace)
    new_name = f"Copy of {source.name}"[:140]
    copy = Campaign.objects.create(
        workspace=request.workspace,
        name=new_name,
        objective=source.objective,
        channel=source.channel,
        target_audience=source.target_audience,
        start_date=source.start_date,
        end_date=source.end_date,
        budget=source.budget,
        status="draft",
        call_to_action=source.call_to_action,
        landing_page_url=source.landing_page_url,
        notes=source.notes,
        is_demo=False,
    )
    record_audit_log(
        request.workspace,
        request.user,
        "campaign.duplicated",
        f"Duplicated campaign '{source.name}' as '{copy.name}'.",
        target_type="Campaign",
        target_id=copy.pk,
    )
    messages.success(request, f"Duplicated as draft '{copy.name}'.")
    return redirect("campaigns:edit", pk=copy.pk)


@workspace_required
@require_POST
def campaign_archive_toggle(request, pk):
    """Archive or restore a campaign via POST."""
    campaign = get_object_or_404(Campaign, pk=pk, workspace=request.workspace)
    if campaign.status == "archived":
        campaign.status = "draft"
        action = "campaign.restored"
        msg = f"Campaign '{campaign.name}' restored as draft."
    else:
        campaign.status = "archived"
        action = "campaign.archived"
        msg = f"Campaign '{campaign.name}' archived."
    campaign.save(update_fields=["status", "updated_at"])
    record_audit_log(
        request.workspace,
        request.user,
        action,
        msg,
        target_type="Campaign",
        target_id=campaign.pk,
    )
    messages.success(request, msg)
    return redirect("campaigns:detail", pk=campaign.pk)


@workspace_required
def campaign_delete(request, pk):
    """Confirm and delete a campaign owned by the current workspace."""
    campaign = get_object_or_404(Campaign, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        name = campaign.name
        campaign_id = campaign.pk
        campaign.delete()
        record_audit_log(
            request.workspace,
            request.user,
            "campaign.deleted",
            f"Deleted campaign '{name}'.",
            target_type="Campaign",
            target_id=campaign_id,
        )
        messages.success(request, f"Campaign '{name}' permanently deleted.")
        return redirect("campaigns:list")

    return render(
        request,
        "campaigns/campaign_confirm_delete.html",
        {"campaign": campaign},
    )
