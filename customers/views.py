import csv

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.mixins import workspace_required
from core.utils import record_audit_log, safe_download_filename, sanitize_csv_cell
from customers.forms import AudienceSegmentForm, ContactForm
from customers.models import (
    CONSENT_STATUS_CHOICES,
    CONTACT_SOURCE_CHOICES,
    AudienceSegment,
    Contact,
)


@workspace_required
def contact_list(request):
    """Search, filter, and paginate contacts in the user's workspace."""
    workspace = request.workspace
    queryset = Contact.objects.filter(workspace=workspace)

    q = request.GET.get("q", "").strip()
    consent = request.GET.get("consent", "").strip()
    source = request.GET.get("source", "").strip()
    tag = request.GET.get("tag", "").strip()

    if q:
        queryset = queryset.filter(
            Q(name__icontains=q)
            | Q(email__icontains=q)
            | Q(phone__icontains=q)
            | Q(tags__icontains=q)
        )
    valid_consents = {c[0] for c in CONSENT_STATUS_CHOICES}
    if consent in valid_consents:
        queryset = queryset.filter(consent_status=consent)

    valid_sources = {s[0] for s in CONTACT_SOURCE_CHOICES}
    if source in valid_sources:
        queryset = queryset.filter(source=source)

    if tag:
        queryset = queryset.filter(tags__icontains=tag.lower())

    paginator = Paginator(queryset, 12)
    page_obj = paginator.get_page(request.GET.get("page"))

    all_contacts = Contact.objects.filter(workspace=workspace)
    summary_counts = {
        "total": all_contacts.count(),
        "subscribed": all_contacts.filter(consent_status="subscribed").count(),
        "pending": all_contacts.filter(consent_status="pending").count(),
        "suppressed_or_unsubscribed": all_contacts.filter(
            consent_status__in=["unsubscribed", "suppressed"]
        ).count(),
        "exportable_real": all_contacts.filter(
            consent_status="subscribed", is_demo=False
        ).count(),
    }

    return render(
        request,
        "customers/contact_list.html",
        {
            "page_obj": page_obj,
            "contacts": page_obj.object_list,
            "q": q,
            "consent": consent,
            "source": source,
            "tag": tag,
            "consent_choices": CONSENT_STATUS_CHOICES,
            "source_choices": CONTACT_SOURCE_CHOICES,
            "summary_counts": summary_counts,
        },
    )


@workspace_required
def contact_create(request):
    """Add an authorized customer or lead contact."""
    workspace = request.workspace
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            contact = form.save(commit=False)
            contact.workspace = workspace
            contact.is_demo = False
            contact.consent_updated_at = timezone.now()
            contact.save()
            record_audit_log(
                workspace,
                request.user,
                "contact.created",
                f"Added contact #{contact.pk} (consent: {contact.consent_status}).",
                target_type="Contact",
                target_id=contact.pk,
            )
            messages.success(request, "Contact saved to your workspace.")
            return redirect("customers:contact_detail", pk=contact.pk)
    else:
        form = ContactForm()

    return render(
        request,
        "customers/contact_form.html",
        {"form": form, "is_edit": False},
    )


@workspace_required
def contact_detail(request, pk):
    """View contact details and consent controls."""
    contact = get_object_or_404(Contact, pk=pk, workspace=request.workspace)
    return render(
        request,
        "customers/contact_detail.html",
        {"contact": contact},
    )


@workspace_required
def contact_update(request, pk):
    """Edit contact fields and update consent timestamp when consent changes."""
    contact = get_object_or_404(Contact, pk=pk, workspace=request.workspace)
    previous_consent = contact.consent_status
    if request.method == "POST":
        form = ContactForm(request.POST, instance=contact)
        if form.is_valid():
            updated = form.save(commit=False)
            if updated.consent_status != previous_consent:
                updated.consent_updated_at = timezone.now()
            updated.save()
            record_audit_log(
                request.workspace,
                request.user,
                "contact.updated",
                f"Updated contact #{updated.pk} (consent: {updated.consent_status}).",
                target_type="Contact",
                target_id=updated.pk,
            )
            messages.success(request, "Contact updated.")
            return redirect("customers:contact_detail", pk=updated.pk)
    else:
        form = ContactForm(instance=contact)

    return render(
        request,
        "customers/contact_form.html",
        {"form": form, "contact": contact, "is_edit": True},
    )


@workspace_required
@require_POST
def contact_set_consent(request, pk):
    """Update a contact's consent/suppression status via POST."""
    contact = get_object_or_404(Contact, pk=pk, workspace=request.workspace)
    new_status = request.POST.get("consent_status", "").strip()
    valid_statuses = {c[0] for c in CONSENT_STATUS_CHOICES}
    if new_status not in valid_statuses:
        messages.error(request, "Invalid consent status selection.")
        return redirect("customers:contact_detail", pk=contact.pk)

    contact.consent_status = new_status
    contact.consent_updated_at = timezone.now()
    contact.save(update_fields=["consent_status", "consent_updated_at", "updated_at"])
    record_audit_log(
        request.workspace,
        request.user,
        "contact.consent_changed",
        f"Changed contact #{contact.pk} consent status to '{new_status}'.",
        target_type="Contact",
        target_id=contact.pk,
    )
    messages.success(
        request,
        f"Consent status updated to '{contact.get_consent_status_display()}'.",
    )
    return redirect("customers:contact_detail", pk=contact.pk)


@workspace_required
def contact_delete(request, pk):
    """Confirm and delete a contact owned by the workspace."""
    contact = get_object_or_404(Contact, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        contact_id = contact.pk
        contact.delete()
        record_audit_log(
            request.workspace,
            request.user,
            "contact.deleted",
            f"Deleted contact #{contact_id}.",
            target_type="Contact",
            target_id=contact_id,
        )
        messages.success(request, "Contact permanently deleted.")
        return redirect("customers:contact_list")

    return render(
        request,
        "customers/contact_confirm_delete.html",
        {"contact": contact},
    )


@workspace_required
def contact_export_csv(request):
    """
    Export permitted marketing contacts as CSV.
    Strictly excludes unsubscribed, suppressed, pending, and sample demo contacts.
    """
    workspace = request.workspace
    queryset = Contact.objects.filter(
        workspace=workspace,
        consent_status="subscribed",
        is_demo=False,
    ).order_by("name", "email")

    q = request.GET.get("q", "").strip()
    source = request.GET.get("source", "").strip()
    tag = request.GET.get("tag", "").strip()
    if q:
        queryset = queryset.filter(
            Q(name__icontains=q)
            | Q(email__icontains=q)
            | Q(phone__icontains=q)
            | Q(tags__icontains=q)
        )
    if source in {s[0] for s in CONTACT_SOURCE_CHOICES}:
        queryset = queryset.filter(source=source)
    if tag:
        queryset = queryset.filter(tags__icontains=tag.lower())

    rows = list(queryset)
    filename = safe_download_filename(
        f"{workspace.name}-subscribed-contacts",
        fallback="subscribed-contacts",
        ext="csv",
    )
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow(
        ["Name", "Email", "Phone", "Source", "Tags", "Consent Status", "Created Date"]
    )
    for contact in rows:
        writer.writerow(
            [
                sanitize_csv_cell(contact.name),
                sanitize_csv_cell(contact.email),
                sanitize_csv_cell(contact.phone),
                sanitize_csv_cell(contact.get_source_display()),
                sanitize_csv_cell(contact.tags),
                sanitize_csv_cell(contact.get_consent_status_display()),
                sanitize_csv_cell(timezone.localtime(contact.created_at).date().isoformat()),
            ]
        )

    record_audit_log(
        workspace,
        request.user,
        "contact.exported",
        f"Exported {len(rows)} subscribed real contacts to CSV (suppressed/unsubscribed excluded).",
        target_type="ContactExport",
    )
    return response


@workspace_required
def segment_list(request):
    """List transparent rule-based audience segments."""
    workspace = request.workspace
    segments = list(AudienceSegment.objects.filter(workspace=workspace))
    segment_cards = [
        {
            "segment": seg,
            "match_count": seg.get_matching_contacts().count(),
            "rules": seg.rule_summary(),
        }
        for seg in segments
    ]
    return render(
        request,
        "customers/segment_list.html",
        {"segment_cards": segment_cards},
    )


@workspace_required
def segment_create(request):
    """Create a transparent audience segment."""
    workspace = request.workspace
    if request.method == "POST":
        form = AudienceSegmentForm(request.POST)
        if form.is_valid():
            segment = form.save(commit=False)
            segment.workspace = workspace
            segment.is_demo = False
            segment.save()
            record_audit_log(
                workspace,
                request.user,
                "segment.created",
                f"Created audience segment '{segment.name}'.",
                target_type="AudienceSegment",
                target_id=segment.pk,
            )
            messages.success(request, f"Audience segment '{segment.name}' created.")
            return redirect("customers:segment_detail", pk=segment.pk)
    else:
        form = AudienceSegmentForm()

    return render(
        request,
        "customers/segment_form.html",
        {"form": form, "is_edit": False},
    )


@workspace_required
def segment_detail(request, pk):
    """Inspect an audience segment's transparent rules and matching contacts."""
    segment = get_object_or_404(AudienceSegment, pk=pk, workspace=request.workspace)
    matching_qs = segment.get_matching_contacts()
    paginator = Paginator(matching_qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "customers/segment_detail.html",
        {
            "segment": segment,
            "rules": segment.rule_summary(),
            "match_count": matching_qs.count(),
            "page_obj": page_obj,
            "contacts": page_obj.object_list,
        },
    )


@workspace_required
def segment_update(request, pk):
    """Edit an audience segment."""
    segment = get_object_or_404(AudienceSegment, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        form = AudienceSegmentForm(request.POST, instance=segment)
        if form.is_valid():
            segment = form.save()
            record_audit_log(
                request.workspace,
                request.user,
                "segment.updated",
                f"Updated audience segment '{segment.name}'.",
                target_type="AudienceSegment",
                target_id=segment.pk,
            )
            messages.success(request, f"Audience segment '{segment.name}' updated.")
            return redirect("customers:segment_detail", pk=segment.pk)
    else:
        form = AudienceSegmentForm(instance=segment)

    return render(
        request,
        "customers/segment_form.html",
        {"form": form, "segment": segment, "is_edit": True},
    )


@workspace_required
def segment_delete(request, pk):
    """Confirm and delete an audience segment."""
    segment = get_object_or_404(AudienceSegment, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        name = segment.name
        segment_id = segment.pk
        segment.delete()
        record_audit_log(
            request.workspace,
            request.user,
            "segment.deleted",
            f"Deleted audience segment '{name}'.",
            target_type="AudienceSegment",
            target_id=segment_id,
        )
        messages.success(request, f"Audience segment '{name}' deleted.")
        return redirect("customers:segment_list")

    return render(
        request,
        "customers/segment_confirm_delete.html",
        {"segment": segment},
    )
