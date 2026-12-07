from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from campaigns.models import Campaign
from catalog.models import Product
from content_studio.forms import ContentStudioForm
from content_studio.models import CONTENT_TYPE_CHOICES, ContentDraft
from content_studio.services import (
    DeterministicTemplateProvider,
    OptionalExternalAIProvider,
)
from core.mixins import workspace_required
from core.utils import record_audit_log, safe_download_filename


@workspace_required
def studio_view(request):
    """Interactive Content Studio for drafting and saving promotional copy."""
    workspace = request.workspace
    generated_meta = None
    ai_provider = OptionalExternalAIProvider()

    initial = {}
    campaign_id = request.GET.get("campaign")
    product_id = request.GET.get("product")

    if campaign_id and campaign_id.isdigit():
        linked_campaign = Campaign.objects.filter(
            pk=int(campaign_id), workspace=workspace
        ).first()
        if linked_campaign:
            initial["campaign"] = linked_campaign
            initial["topic"] = linked_campaign.name
            initial["audience"] = linked_campaign.target_audience
            initial["call_to_action"] = linked_campaign.call_to_action
            initial["title"] = f"{linked_campaign.name} Draft"[:150]

    if product_id and product_id.isdigit():
        linked_product = Product.objects.filter(
            pk=int(product_id), workspace=workspace
        ).first()
        if linked_product:
            initial["product"] = linked_product
            initial.setdefault("topic", linked_product.name)
            initial.setdefault("title", f"{linked_product.name} Promotion"[:150])
            if linked_product.description:
                initial.setdefault("key_benefit", linked_product.description[:250])

    if request.method == "POST":
        action = request.POST.get("studio_action", "save")
        if action in {"generate_template", "generate_ai"}:
            form = ContentStudioForm(
                request.POST, workspace=workspace, require_body=False
            )
            if form.is_valid():
                cd = form.cleaned_data
                product_obj = cd.get("product")
                campaign_obj = cd.get("campaign")
                product_price = product_obj.formatted_price if product_obj else ""
                link_url = (
                    (campaign_obj.landing_page_url if campaign_obj else "")
                    or (product_obj.product_url if product_obj else "")
                    or workspace.website
                )
                provider = (
                    ai_provider
                    if action == "generate_ai" and ai_provider.is_configured()
                    else DeterministicTemplateProvider()
                )
                generated = provider.generate(
                    business_name=workspace.name,
                    content_type=cd["content_type"],
                    topic=cd["topic"],
                    audience=cd.get("audience", ""),
                    tone=cd.get("tone", "friendly"),
                    key_benefit=cd.get("key_benefit", ""),
                    call_to_action=cd.get("call_to_action", ""),
                    keywords=cd.get("keywords", ""),
                    product_price=product_price,
                    link_url=link_url,
                )
                mutable_data = request.POST.copy()
                if not mutable_data.get("title"):
                    mutable_data["title"] = f"{cd['topic']} ({dict(CONTENT_TYPE_CHOICES).get(cd['content_type'], 'Draft')})"[:150]
                mutable_data["subject_line"] = generated.subject_line
                mutable_data["body"] = generated.body
                mutable_data["generation_source_value"] = generated.generation_source
                form = ContentStudioForm(
                    mutable_data, workspace=workspace, require_body=True
                )
                generated_meta = generated
                messages.info(request, generated.notice)
        else:
            form = ContentStudioForm(
                request.POST, workspace=workspace, require_body=True
            )
            if form.is_valid():
                draft = form.save(commit=False)
                draft.workspace = workspace
                draft.is_demo = False
                posted_source = request.POST.get("generation_source_value", "template")
                if posted_source not in {"template", "manual", "ai_provider"}:
                    posted_source = "manual"
                draft.generation_source = posted_source
                draft.save()
                record_audit_log(
                    workspace,
                    request.user,
                    "content.saved",
                    f"Saved content draft '{draft.title}'.",
                    target_type="ContentDraft",
                    target_id=draft.pk,
                )
                messages.success(request, f"Draft '{draft.title}' saved to your Content Studio.")
                return redirect("content_studio:draft_edit", pk=draft.pk)
    else:
        form = ContentStudioForm(initial=initial, workspace=workspace, require_body=False)

    return render(
        request,
        "content_studio/studio.html",
        {
            "form": form,
            "generated_meta": generated_meta,
            "ai_configured": ai_provider.is_configured(),
            "recent_drafts": ContentDraft.objects.filter(workspace=workspace)[:5],
        },
    )


@workspace_required
def draft_list(request):
    """List, search, filter, and paginate saved content drafts."""
    workspace = request.workspace
    queryset = ContentDraft.objects.filter(workspace=workspace).select_related(
        "campaign", "product"
    )
    q = request.GET.get("q", "").strip()
    content_type = request.GET.get("type", "").strip()

    if q:
        queryset = queryset.filter(
            Q(title__icontains=q)
            | Q(topic__icontains=q)
            | Q(body__icontains=q)
        )
    valid_types = {choice[0] for choice in CONTENT_TYPE_CHOICES}
    if content_type in valid_types:
        queryset = queryset.filter(content_type=content_type)

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "content_studio/draft_list.html",
        {
            "page_obj": page_obj,
            "drafts": page_obj.object_list,
            "q": q,
            "content_type": content_type,
            "content_type_choices": CONTENT_TYPE_CHOICES,
            "total_count": ContentDraft.objects.filter(workspace=workspace).count(),
        },
    )


@workspace_required
def draft_edit(request, pk):
    """View, edit, copy, or export an existing saved content draft."""
    draft = get_object_or_404(ContentDraft, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        form = ContentStudioForm(
            request.POST, instance=draft, workspace=request.workspace, require_body=True
        )
        if form.is_valid():
            updated = form.save()
            record_audit_log(
                request.workspace,
                request.user,
                "content.updated",
                f"Updated content draft '{updated.title}'.",
                target_type="ContentDraft",
                target_id=updated.pk,
            )
            messages.success(request, f"Draft '{updated.title}' updated.")
            return redirect("content_studio:draft_edit", pk=updated.pk)
    else:
        form = ContentStudioForm(
            instance=draft, workspace=request.workspace, require_body=True
        )

    return render(
        request,
        "content_studio/draft_edit.html",
        {"form": form, "draft": draft},
    )


@workspace_required
def draft_export(request, pk):
    """Export a saved content draft as plain text."""
    draft = get_object_or_404(ContentDraft, pk=pk, workspace=request.workspace)
    filename = safe_download_filename(draft.title, fallback="content-draft", ext="txt")
    response = HttpResponse(
        draft.to_plain_text(),
        content_type="text/plain; charset=utf-8",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@workspace_required
def draft_delete(request, pk):
    """Confirm and delete a content draft owned by the active workspace."""
    draft = get_object_or_404(ContentDraft, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        title = draft.title
        draft_id = draft.pk
        draft.delete()
        record_audit_log(
            request.workspace,
            request.user,
            "content.deleted",
            f"Deleted content draft '{title}'.",
            target_type="ContentDraft",
            target_id=draft_id,
        )
        messages.success(request, f"Draft '{title}' permanently deleted.")
        return redirect("content_studio:draft_list")

    return render(
        request,
        "content_studio/draft_confirm_delete.html",
        {"draft": draft},
    )
