"""Template context helpers for navigation state, workspace info, and demo mode."""
from __future__ import annotations

from django.conf import settings


def workspace_context(request):
    workspace = getattr(request, "workspace", None)
    has_demo_data = False
    if workspace is not None and workspace.pk:
        has_demo_data = workspace.demo_mode_enabled or workspace.campaigns.filter(is_demo=True).exists()

    resolver = getattr(request, "resolver_match", None)
    active_namespace = resolver.namespace if resolver else ""
    active_url_name = resolver.url_name if resolver else ""

    return {
        "current_workspace": workspace,
        "has_demo_data": has_demo_data,
        "active_namespace": active_namespace,
        "active_url_name": active_url_name,
        "ai_provider_configured": bool(getattr(settings, "AI_PROVIDER_API_KEY", "")),
    }
