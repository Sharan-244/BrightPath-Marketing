from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from catalog.forms import ProductForm
from catalog.models import Product
from core.mixins import workspace_required
from core.utils import record_audit_log


@workspace_required
def product_list(request):
    """Display paginated, searchable catalog scoped to the active workspace."""
    workspace = request.workspace
    queryset = Product.objects.filter(workspace=workspace)

    q = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    category_filter = request.GET.get("category", "").strip()

    if q:
        queryset = queryset.filter(
            Q(name__icontains=q)
            | Q(description__icontains=q)
            | Q(category__icontains=q)
        )
    if status_filter in {"active", "draft", "archived"}:
        queryset = queryset.filter(status=status_filter)
    if category_filter:
        queryset = queryset.filter(category__iexact=category_filter)

    categories = (
        Product.objects.filter(workspace=workspace)
        .exclude(category="")
        .values_list("category", flat=True)
        .distinct()
        .order_by("category")
    )

    paginator = Paginator(queryset, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "catalog/product_list.html",
        {
            "page_obj": page_obj,
            "products": page_obj.object_list,
            "q": q,
            "status_filter": status_filter,
            "category_filter": category_filter,
            "categories": categories,
            "total_count": Product.objects.filter(workspace=workspace).count(),
        },
    )


@workspace_required
def product_create(request):
    """Create a new product or service inside the active workspace."""
    workspace = request.workspace
    if request.method == "POST":
        form = ProductForm(request.POST, request.FILES, workspace=workspace)
        if form.is_valid():
            product = form.save(commit=False)
            product.workspace = workspace
            product.is_demo = False
            product.save()
            record_audit_log(
                workspace,
                request.user,
                "product.created",
                f"Created catalog item '{product.name}'.",
                target_type="Product",
                target_id=product.pk,
            )
            messages.success(request, f"'{product.name}' has been added to your catalog.")
            return redirect("catalog:detail", pk=product.pk)
    else:
        form = ProductForm(workspace=workspace)

    return render(
        request,
        "catalog/product_form.html",
        {"form": form, "is_edit": False},
    )


@workspace_required
def product_detail(request, pk):
    """View details and linked content drafts for a workspace product."""
    product = get_object_or_404(Product, pk=pk, workspace=request.workspace)
    related_drafts = product.content_drafts.filter(workspace=request.workspace).order_by("-updated_at")[:10]
    return render(
        request,
        "catalog/product_detail.html",
        {"product": product, "related_drafts": related_drafts},
    )


@workspace_required
def product_update(request, pk):
    """Update an existing workspace product."""
    product = get_object_or_404(Product, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        form = ProductForm(
            request.POST, request.FILES, instance=product, workspace=request.workspace
        )
        if form.is_valid():
            product = form.save()
            record_audit_log(
                request.workspace,
                request.user,
                "product.updated",
                f"Updated catalog item '{product.name}'.",
                target_type="Product",
                target_id=product.pk,
            )
            messages.success(request, f"'{product.name}' has been updated.")
            return redirect("catalog:detail", pk=product.pk)
    else:
        form = ProductForm(instance=product, workspace=request.workspace)

    return render(
        request,
        "catalog/product_form.html",
        {"form": form, "product": product, "is_edit": True},
    )


@workspace_required
@require_POST
def product_archive_toggle(request, pk):
    """Archive or restore a product safely via POST."""
    product = get_object_or_404(Product, pk=pk, workspace=request.workspace)
    if product.status == "archived":
        product.status = "active"
        action = "product.restored"
        msg = f"'{product.name}' restored to active catalog."
    else:
        product.status = "archived"
        action = "product.archived"
        msg = f"'{product.name}' archived."
    product.save(update_fields=["status", "updated_at"])
    record_audit_log(
        request.workspace,
        request.user,
        action,
        msg,
        target_type="Product",
        target_id=product.pk,
    )
    messages.success(request, msg)
    return redirect("catalog:detail", pk=product.pk)


@workspace_required
def product_delete(request, pk):
    """Confirm and delete a product owned by the current workspace."""
    product = get_object_or_404(Product, pk=pk, workspace=request.workspace)
    if request.method == "POST":
        name = product.name
        product_id = product.pk
        product.delete()
        record_audit_log(
            request.workspace,
            request.user,
            "product.deleted",
            f"Deleted catalog item '{name}'.",
            target_type="Product",
            target_id=product_id,
        )
        messages.success(request, f"'{name}' was permanently deleted.")
        return redirect("catalog:list")

    return render(
        request,
        "catalog/product_confirm_delete.html",
        {"product": product},
    )
