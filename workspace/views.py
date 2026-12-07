import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from analytics.models import CampaignMetric
from core.demo import clear_demo_for_workspace, seed_demo_for_workspace
from core.mixins import workspace_required
from core.utils import record_audit_log, safe_download_filename
from workspace.forms import BusinessProfileForm, OnboardingForm
from workspace.models import BusinessProfile


@login_required
def onboarding_view(request):
    """Collect core business details on first sign-in or let user update onboarding."""
    workspace = getattr(request, "workspace", None)
    if workspace and workspace.onboarding_completed:
        return redirect("core:dashboard")

    if request.method == "POST":
        form = OnboardingForm(request.POST, instance=workspace)
        if form.is_valid():
            profile = form.save(commit=False)
            profile.owner = request.user
            profile.onboarding_completed = True
            profile.save()
            if form.cleaned_data.get("load_sample_data"):
                seed_demo_for_workspace(profile)
                messages.success(
                    request,
                    f"Welcome! '{profile.name}' is set up with clearly labelled sample demo data.",
                )
            else:
                messages.success(
                    request,
                    f"Welcome! Your workspace '{profile.name}' is ready.",
                )
            record_audit_log(
                profile,
                request.user,
                "workspace.onboarded",
                f"Completed onboarding for '{profile.name}'.",
                target_type="BusinessProfile",
                target_id=profile.pk,
            )
            return redirect("core:dashboard")
    else:
        form = OnboardingForm(instance=workspace)

    return render(
        request,
        "workspace/onboarding.html",
        {"form": form},
    )


@workspace_required
def settings_view(request):
    """Manage business profile, timezone/currency, demo mode, and data export."""
    workspace = request.workspace
    if request.method == "POST":
        form = BusinessProfileForm(request.POST, request.FILES, instance=workspace)
        if form.is_valid():
            updated = form.save()
            record_audit_log(
                updated,
                request.user,
                "workspace.updated",
                f"Updated business profile settings for '{updated.name}'.",
                target_type="BusinessProfile",
                target_id=updated.pk,
            )
            messages.success(request, "Workspace settings saved.")
            return redirect("workspace:settings")
    else:
        form = BusinessProfileForm(instance=workspace)

    demo_counts = {
        "products": workspace.products.filter(is_demo=True).count(),
        "campaigns": workspace.campaigns.filter(is_demo=True).count(),
        "drafts": workspace.content_drafts.filter(is_demo=True).count(),
        "contacts": workspace.contacts.filter(is_demo=True).count(),
        "metrics": workspace.metrics.filter(is_demo=True).count(),
    }
    demo_total = sum(demo_counts.values())

    return render(
        request,
        "workspace/settings.html",
        {
            "form": form,
            "workspace": workspace,
            "demo_counts": demo_counts,
            "demo_total": demo_total,
            "recent_audit_logs": workspace.audit_logs.all()[:10],
        },
    )


@workspace_required
@require_POST
def demo_load_view(request):
    """Load idempotent sample demo records for the current workspace."""
    created = seed_demo_for_workspace(request.workspace)
    if created:
        messages.success(
            request,
            "Sample demo data loaded. Sample items are clearly marked and kept separate from real analytics.",
        )
    else:
        messages.info(request, "Sample demo data is already loaded in this workspace.")
    return redirect(request.POST.get("next") or "workspace:settings")


@workspace_required
@require_POST
def demo_clear_view(request):
    """Remove all sample demo records from the current workspace."""
    removed = clear_demo_for_workspace(request.workspace)
    messages.success(
        request,
        f"Cleared {removed} sample demo record(s). Your real workspace data was not affected.",
    )
    return redirect(request.POST.get("next") or "workspace:settings")


@workspace_required
def export_workspace_json(request):
    """Export all workspace-owned records as structured JSON for data portability."""
    workspace = request.workspace
    payload = {
        "exported_at": timezone.now().isoformat(),
        "workspace": {
            "name": workspace.name,
            "business_type": workspace.business_type,
            "category": workspace.category,
            "description": workspace.description,
            "website": workspace.website,
            "contact_email": workspace.contact_email,
            "location": workspace.location,
            "currency": workspace.currency,
            "timezone": workspace.timezone,
            "primary_goal": workspace.primary_goal,
        },
        "products": [
            {
                "name": p.name,
                "category": p.category,
                "price": str(p.price),
                "currency": p.currency,
                "status": p.status,
                "product_url": p.product_url,
                "description": p.description,
                "is_demo": p.is_demo,
            }
            for p in workspace.products.all()
        ],
        "campaigns": [
            {
                "name": c.name,
                "objective": c.objective,
                "channel": c.channel,
                "target_audience": c.target_audience,
                "start_date": c.start_date.isoformat(),
                "end_date": c.end_date.isoformat() if c.end_date else None,
                "budget": str(c.budget) if c.budget is not None else None,
                "status": c.status,
                "call_to_action": c.call_to_action,
                "landing_page_url": c.landing_page_url,
                "is_demo": c.is_demo,
            }
            for c in workspace.campaigns.all()
        ],
        "content_drafts": [
            {
                "title": d.title,
                "content_type": d.content_type,
                "topic": d.topic,
                "tone": d.tone,
                "subject_line": d.subject_line,
                "body": d.body,
                "generation_source": d.generation_source,
                "is_demo": d.is_demo,
            }
            for d in workspace.content_drafts.all()
        ],
        "contacts": [
            {
                "name": c.name,
                "email": c.email,
                "phone": c.phone,
                "source": c.source,
                "consent_status": c.consent_status,
                "tags": c.tags,
                "is_demo": c.is_demo,
            }
            for c in workspace.contacts.all()
        ],
        "metrics": [
            {
                "campaign": m.campaign.name,
                "date": m.date.isoformat(),
                "channel": m.channel,
                "source_type": m.source_type,
                "spend": str(m.spend),
                "impressions": m.impressions,
                "clicks": m.clicks,
                "visits": m.visits,
                "leads": m.leads,
                "conversions": m.conversions,
                "is_demo": m.is_demo,
            }
            for m in CampaignMetric.objects.filter(workspace=workspace).select_related("campaign")
        ],
    }

    filename = safe_download_filename(
        f"{workspace.name}-workspace-backup",
        fallback="workspace-backup",
        ext="json",
    )
    response = HttpResponse(
        json.dumps(payload, indent=2),
        content_type="application/json; charset=utf-8",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    record_audit_log(
        workspace,
        request.user,
        "workspace.exported",
        "Exported full workspace backup as JSON.",
        target_type="BusinessProfile",
        target_id=workspace.pk,
    )
    return response
